//! L'autre bout du fil : ce que font un jeu ou un service pour se faire ouvrir. Sert aux essais et aux robots de charge,
//! et montre exactement ce qu'un vrai client doit écrire.
use crate::keys::{self, Key, Side};
use aelyra_wire::*;
use futures_util::{SinkExt, StreamExt};
use rustls::{ClientConfig, RootCertStore, pki_types::ServerName};
use std::{net::SocketAddr, sync::Arc};
use tokio::{
    io::{AsyncRead, AsyncWrite},
    net::TcpStream,
};
use tokio_rustls::TlsConnector;
use tokio_tungstenite::{WebSocketStream, client_async_with_config, tungstenite::Bytes, tungstenite::Message, tungstenite::protocol::WebSocketConfig};

pub trait Pipe: AsyncRead + AsyncWrite + Unpin + Send {}
impl<T: AsyncRead + AsyncWrite + Unpin + Send> Pipe for T {}

/// Certificats de confiance et nom attendu, pour une adresse chiffrée.
#[derive(Clone)]
pub struct Trust {
    pub config: Arc<ClientConfig>,
    pub name: String,
}
impl Trust {
    pub fn new(roots: RootCertStore, name: &str) -> Result<Self, String> {
        let config = ClientConfig::builder_with_provider(Arc::new(rustls::crypto::aws_lc_rs::default_provider()))
            .with_safe_default_protocol_versions()
            .map_err(|e| e.to_string())?
            .with_root_certificates(roots)
            .with_no_client_auth();
        Ok(Self { config: Arc::new(config), name: name.to_owned() })
    }
}

pub struct Dial {
    pub ws: WebSocketStream<Box<dyn Pipe>>,
}
impl Dial {
    pub async fn open(to: SocketAddr, trust: Option<&Trust>) -> Result<Self, String> {
        let tcp = TcpStream::connect(to).await.map_err(|e| e.to_string())?;
        let _ = tcp.set_nodelay(true);
        let pipe: Box<dyn Pipe> = match trust {
            None => Box::new(tcp),
            Some(t) => {
                let name = ServerName::try_from(t.name.clone()).map_err(|e| e.to_string())?;
                Box::new(TlsConnector::from(t.config.clone()).connect(name, tcp).await.map_err(|e| e.to_string())?)
            }
        };
        let config = WebSocketConfig::default().read_buffer_size(4096).write_buffer_size(4096);
        let (ws, _) = client_async_with_config("ws://aelyra/", pipe, Some(config)).await.map_err(|e| e.to_string())?;
        Ok(Self { ws })
    }
    pub async fn send(&mut self, msg: &impl Wire) -> Result<(), String> {
        self.send_bytes(msg.encode().map_err(|e| e.to_string())?).await
    }
    pub async fn send_bytes(&mut self, bytes: Vec<u8>) -> Result<(), String> {
        self.ws.send(Message::binary(bytes)).await.map_err(|e| e.to_string())
    }
    /// Le prochain message, ou rien si la connexion est finie.
    pub async fn hear<T: Wire>(&mut self) -> Option<T> {
        T::decode(&self.hear_bytes().await?).ok()
    }
    pub async fn hear_bytes(&mut self) -> Option<Bytes> {
        loop {
            match self.ws.next().await?.ok()? {
                Message::Binary(b) => return Some(b),
                Message::Ping(_) | Message::Pong(_) => {}
                _ => return None,
            }
        }
    }

    pub async fn player(to: SocketAddr, trust: Option<&Trust>, passport: Vec<u8>) -> Result<Self, String> {
        let mut d = Self::open(to, trust).await?;
        d.send(&ClientUp::Hello { contract: CONTRACT, passport }).await?;
        Ok(d)
    }
    pub async fn service(to: SocketAddr, trust: Option<&Trust>, role: Role, id: &str, key: &Key) -> Result<Self, String> {
        let mut d = Self::open(to, trust).await?;
        let Some(Gate::Challenge { nonce: challenge }) = d.hear().await else { return Err("pas de question".into()) };
        let nonce = keys::random::<32>()?;
        let mac = keys::prove(key, Side::Service, role, id, &challenge, &nonce);
        d.send(&Gate::Proof { role, id: id.into(), nonce, mac }).await?;
        match d.hear().await {
            // Un faux Royaume ne connaît pas la clé : on ne lui dit rien de plus.
            Some(Gate::Accept { mac }) if keys::proven(key, Side::Realm, role, id, &challenge, &nonce, &mac) => Ok(d),
            _ => Err("clé refusée".into()),
        }
    }
}
