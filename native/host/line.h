// Le fil de l'hôte d'essai vers le Royaume : un WebSocket client, sur la machine elle-même et nulle part ailleurs.
//
// Unreal a son propre client, avec TLS. Celui-ci n'en a pas : il refuse donc toute autre adresse que la boucle locale.
// L'en-tête « Sec-WebSocket-Accept » n'est pas relu : la poignée de main qui suit prouve bien davantage.
#pragma once
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cerrno>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "../net/contract.h"

namespace aelyra::host {

class Line {
public:
    ~Line() { close(); }
    int fd() const { return fd_; }
    bool open() const { return stage_ == Open; }
    bool writing() const { return stage_ == Connecting || !out_.empty(); }

    bool dial(uint16_t port) {
        close();
        fd_ = ::socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
        if (fd_ < 0) return false;
        const int one = 1;
        ::setsockopt(fd_, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
        sockaddr_in to = {};
        to.sin_family = AF_INET;
        to.sin_port = htons(port);
        to.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        if (::connect(fd_, reinterpret_cast<sockaddr*>(&to), sizeof to) < 0 && errno != EINPROGRESS) { close(); return false; }
        stage_ = Connecting;
        out_ = "GET / HTTP/1.1\r\nHost: aelyra\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: YWVseXJhIGJhbmMgZXNzYQ==\r\n\r\n";
        return true;
    }
    void close() {
        if (fd_ >= 0) ::close(fd_);
        fd_ = -1;
        stage_ = Off;
        in_.clear();
        out_.clear();
        part_.clear();
        parting_ = false;
    }
    void send(std::string_view message) { frame(message, 0x82); }

    // Écrit ce qui peut partir sans attendre. Rend faux quand le fil est coupé.
    bool push() {
        if (fd_ < 0) return false;
        while (!out_.empty()) {
            const ssize_t n = ::send(fd_, out_.data(), out_.size(), MSG_NOSIGNAL);
            if (n < 0) { if (errno == EAGAIN || errno == ENOTCONN) break; return false; }
            out_.erase(0, size_t(n));
            if (stage_ == Connecting) stage_ = Asking;
        }
        return true;
    }
    // Lit ce qui est arrivé, sans attendre. Rend faux quand le fil est coupé ; ce qui a été lu avant compte quand même.
    bool pull(std::vector<std::string>& heard) {
        if (fd_ < 0) return false;
        char buf[65536];
        for (;;) {
            const ssize_t n = ::recv(fd_, buf, sizeof buf, 0);
            if (n == 0) return false;
            if (n < 0) { if (errno == EAGAIN || errno == ENOTCONN) break; return false; }
            in_.append(buf, size_t(n));
        }
        if (stage_ == Asking) {
            const size_t end = in_.find("\r\n\r\n");
            if (end == std::string::npos) return in_.size() < 8192;
            if (in_.compare(0, 12, "HTTP/1.1 101") != 0) return false;
            in_.erase(0, end + 4);
            stage_ = Open;
        }
        return stage_ != Open || cut(heard);
    }

private:
    enum Stage : uint8_t { Off, Connecting, Asking, Open } stage_ = Off;
    int fd_ = -1;
    std::string in_, out_, part_;
    bool parting_ = false;

    // Un client masque ce qu'il envoie. Le masque protège les relais entre deux machines : ici il n'y en a aucun, zéro suffit.
    void frame(std::string_view body, uint8_t first) {
        out_ += char(first);
        if (body.size() < 126) out_ += char(0x80 | body.size());
        else {
            const int wide = body.size() < 65536 ? 2 : 8;
            out_ += char(wide == 2 ? 0xFE : 0xFF);
            for (int i = wide - 1; i >= 0; --i) out_ += char(uint8_t(uint64_t(body.size()) >> (8 * i)));
        }
        out_.append(4, '\0');
        out_.append(body);
    }
    bool cut(std::vector<std::string>& heard) {
        size_t at = 0;
        while (in_.size() - at >= 2) {
            const uint8_t first = uint8_t(in_[at]), second = uint8_t(in_[at + 1]);
            size_t start = at + 2;
            uint64_t size = second;
            if ((first & 0x70) || (second & 0x80)) return false;
            if (second > 125) {
                const size_t wide = second == 126 ? 2 : 8;
                if (in_.size() < start + wide) break;
                size = 0;
                for (size_t i = 0; i < wide; ++i) size = size << 8 | uint8_t(in_[start + i]);
                start += wide;
            }
            if (size > net::kServiceMessage) return false;
            if (in_.size() < start + size) break;
            const std::string_view body(in_.data() + start, size_t(size));
            const uint8_t kind = first & 15;
            if (kind == 8) return false;
            if (kind == 9) frame(body, 0x8A);
            else if (kind < 8) {
                if ((kind == 0) != parting_ || kind == 1) return false;
                part_.append(body);
                parting_ = !(first & 0x80);
                if (!parting_) { heard.push_back(std::move(part_)); part_.clear(); }
            }
            at = start + size_t(size);
        }
        in_.erase(0, at);
        return true;
    }
};

}  // namespace aelyra::host
