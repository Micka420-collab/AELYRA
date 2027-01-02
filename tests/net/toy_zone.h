// Un serveur de zone minuscule, pour les essais seulement : des corps sans monde, un compteur pour dossier.
// Il se sert de ZoneLink exactement comme le fera Unreal : mêmes appels, mêmes ordres, même règle d'emploi.
#pragma once
#include <cstdlib>
#include <map>
#include <string>
#include <vector>

#include "../../native/net/zone_link.h"

namespace aelyra::net {

struct Toy {
    uint64_t steps = 0;        // ce qui doit survivre à tous les passages
    uint32_t connection = 0;   // 0 : plus personne au bout du fil
    bool fighting = false;
    uint64_t scene = 0;
    std::string school;        // l'arme en main : seul le serveur de zone la connaît
};

class ToyZone {
public:
    ZoneLink link;
    std::map<std::string, Toy> toys;
    std::vector<std::string> events;  // ce que l'essai observe, une ligne par fait

    ToyZone(std::string id, uint64_t boot, uint16_t port, uint8_t slots, uint64_t load_ms, uint64_t unload_ms = 0, std::vector<uint64_t> past = {})
        : link(std::move(id), boot, "127.0.0.1", port, slots, {}, std::move(past)), load_ms_(load_ms), unload_ms_(unload_ms) {}

    void tick(uint64_t now) {
        link.tick(now, 1000);
        obey(now);
        for (uint64_t scene : due(now, loading_)) link.opened(now, scene);
        for (uint64_t scene : due(now, unloading_)) link.closed(now, scene);
        obey(now);
    }
    void receive(uint64_t now, std::string_view bytes) { link.receive(now, bytes); obey(now); }

    bool login(uint64_t now, const std::array<uint8_t, 16>& ticket, uint32_t connection) {
        Arrival a;
        if (!link.arrive(now, ticket, a)) return false;
        Toy& toy = toys[a.who];
        if (a.fresh) {
            toy = Toy();
            toy.steps = a.body->dossier.state.empty() ? 0 : std::strtoull(a.body->dossier.state.c_str(), nullptr, 10);
            toy.school = a.body->hero.school;
        } else if (toy.connection) {
            say("close " + std::to_string(toy.connection));
        }
        toy.scene = a.body->scene;
        toy.connection = connection;
        say(std::string(a.fresh ? "spawn " : "attach ") + a.who + " " + std::to_string(toy.steps));
        obey(now);
        return true;
    }
    std::string* holder(uint32_t connection) {
        for (auto& row : toys) if (row.second.connection == connection) { held_ = row.first; return &held_; }
        return nullptr;
    }
    void hangup(uint64_t now, uint32_t connection, bool politely) {
        std::string* who = holder(connection);
        if (!who) return;
        Toy& toy = toys[*who];
        toy.connection = 0;
        if (politely) link.quit(now, *who); else link.lost(now, *who, toy.fighting);
        obey(now);
    }

    void obey(uint64_t now) {
        while (!link.orders.empty()) {
            std::vector<Order> todo;
            todo.swap(link.orders);
            for (auto& o : todo) one(now, o);
        }
    }

private:
    std::map<uint64_t, uint64_t> loading_, unloading_;  // scène -> heure où ce sera fait
    uint64_t load_ms_, unload_ms_;
    std::string held_;

    static std::vector<uint64_t> due(uint64_t now, std::map<uint64_t, uint64_t>& work) {
        std::vector<uint64_t> done;
        for (auto& row : work) if (now >= row.second) done.push_back(row.first);
        for (uint64_t scene : done) work.erase(scene);
        return done;
    }

    void say(std::string line) { events.push_back(std::move(line)); }
    void one(uint64_t now, const Order& o) {
        switch (o.kind) {
            case Order::Open: loading_[o.scene] = now + load_ms_; return;
            case Order::Close:
                say("unload " + std::to_string(o.scene));
                loading_.erase(o.scene);
                if (unload_ms_) unloading_[o.scene] = now + unload_ms_; else link.closed(now, o.scene);
                return;
            case Order::Leave: {
                auto it = toys.find(o.who);
                if (it == toys.end()) { say("bug départ sans corps " + o.who); return; }
                if (it->second.fighting && !o.forced) { link.stays(now, o.who, "Tu te bats encore."); return; }
                say("left " + o.who + " " + std::to_string(it->second.steps) + " " + (o.forced ? "forced" : o.exit == Exit::Asked ? "asked" : "lost"));
                if (it->second.connection) say("close " + std::to_string(it->second.connection));
                std::string state = std::to_string(it->second.steps);
                toys.erase(it);
                link.left(now, o.who, std::move(state));
                return;
            }
            case Order::Listen: {
                auto me = toys.find(o.who);
                std::vector<std::string> near;
                if (me != toys.end()) for (auto& row : toys) if (row.second.scene == me->second.scene) near.push_back(row.first);
                link.ears(uint32_t(o.n), std::move(near));
                return;
            }
            case Order::Noted: say("noted " + o.who + " " + std::to_string(o.n) + " " + (o.ok ? "1" : "0") + " " + o.why); return;
            case Order::Refused: say("refused " + o.who + " " + o.why); return;
            case Order::Hero: {
                const Hero& card = link.find(o.who)->hero;
                say("hero " + o.who + " " + card.name);
                // Une fiche d'avant le dernier changement d'arme, ou celle d'un grand livre plus ancien : on redit ce qui est vrai.
                auto it = toys.find(o.who);
                if (it != toys.end() && it->second.school != card.school) link.fact(now, o.who, "school", {Value::of(it->second.school)});
                return;
            }
            case Order::Ties: case Order::World: return;
        }
    }
};

}  // namespace aelyra::net
