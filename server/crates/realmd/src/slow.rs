//! Un flux dont la lecture a un débit maximal.
//!
//! C'est la seule limite qui vaut pour tout ce qu'un inconnu peut envoyer : poignée de main sans fin, trames vides,
//! morceaux de messages. Au-delà du débit, on ne lit plus : TCP ralentit l'expéditeur, et le Royaume ne travaille pas.
use std::{
    future::Future,
    pin::Pin,
    task::{Context, Poll, ready},
    time::Duration,
};
use tokio::{
    io::{AsyncRead, AsyncWrite, ReadBuf},
    time::{Instant, Sleep, sleep_until},
};

pub struct Slow<S> {
    inner: S,
    per_s: f64,
    burst: f64,
    left: f64,
    at: Instant,
    nap: Option<Pin<Box<Sleep>>>,
}
impl<S> Slow<S> {
    pub fn new(inner: S, per_s: f64, burst: f64) -> Self {
        Self { inner, per_s, burst, left: burst, at: Instant::now(), nap: None }
    }
    pub fn get_ref(&self) -> &S {
        &self.inner
    }
    /// Une identité prouvée mérite un débit de service.
    pub fn free(&mut self) {
        (self.per_s, self.burst, self.left, self.nap) = (f64::MAX, f64::MAX, f64::MAX, None);
    }
}
impl<S: AsyncRead + Unpin> AsyncRead for Slow<S> {
    fn poll_read(self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &mut ReadBuf<'_>) -> Poll<std::io::Result<()>> {
        let me = self.get_mut();
        loop {
            if let Some(nap) = &mut me.nap {
                ready!(nap.as_mut().poll(cx));
                me.nap = None;
            }
            let now = Instant::now();
            me.left = (me.left + (now - me.at).as_secs_f64() * me.per_s).min(me.burst);
            me.at = now;
            if me.left >= 1.0 {
                break;
            }
            // On attend de quoi lire un vrai morceau, pour ne pas se réveiller à chaque octet.
            let pause = (me.burst / 8.0 - me.left).max(1.0) / me.per_s;
            me.nap = Some(Box::pin(sleep_until(now + Duration::from_secs_f64(pause.min(60.0)))));
        }
        let room = (me.left as usize).min(buf.remaining());
        let mut part = ReadBuf::new(buf.initialize_unfilled_to(room));
        ready!(Pin::new(&mut me.inner).poll_read(cx, &mut part))?;
        let n = part.filled().len();
        buf.advance(n);
        me.left -= n as f64;
        Poll::Ready(Ok(()))
    }
}
impl<S: AsyncWrite + Unpin> AsyncWrite for Slow<S> {
    fn poll_write(self: Pin<&mut Self>, cx: &mut Context<'_>, buf: &[u8]) -> Poll<std::io::Result<usize>> {
        Pin::new(&mut self.get_mut().inner).poll_write(cx, buf)
    }
    fn poll_write_vectored(self: Pin<&mut Self>, cx: &mut Context<'_>, bufs: &[std::io::IoSlice<'_>]) -> Poll<std::io::Result<usize>> {
        Pin::new(&mut self.get_mut().inner).poll_write_vectored(cx, bufs)
    }
    fn is_write_vectored(&self) -> bool {
        self.inner.is_write_vectored()
    }
    fn poll_flush(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<std::io::Result<()>> {
        Pin::new(&mut self.get_mut().inner).poll_flush(cx)
    }
    fn poll_shutdown(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<std::io::Result<()>> {
        Pin::new(&mut self.get_mut().inner).poll_shutdown(cx)
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used)]
mod tests {
    use super::*;
    use tokio::io::{AsyncReadExt, AsyncWriteExt};

    #[tokio::test(start_paused = true)]
    async fn le_debit_lu_est_borne_et_rien_ne_se_perd() {
        let (mut far, near) = tokio::io::duplex(1 << 20);
        let sent: Vec<u8> = (0..100_000u32).map(|n| n as u8).collect();
        far.write_all(&sent).await.unwrap();
        drop(far);
        let start = Instant::now();
        let mut got = vec![];
        Slow::new(near, 10_000.0, 20_000.0).read_to_end(&mut got).await.unwrap();
        assert!(got == sent);
        // 100 000 octets, dont 20 000 tout de suite : huit secondes pour le reste.
        let took = start.elapsed().as_secs_f64();
        assert!((7.9..8.6).contains(&took), "{took} s");
    }
}
