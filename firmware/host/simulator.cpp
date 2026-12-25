// A receiver without the hardware: made-up aircraft, drones and sound go through the real code,
// and come out on a TCP port in the same frames as on USB.
//
//     skywatch-sim [port] [latitude longitude]
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cerrno>
#include <chrono>
#include <cmath>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>

#include "audio.h"
#include "fake.h"
#include "framing.h"
#include "receiver.h"

using namespace skywatch;

namespace {

constexpr double METRES_PER_DEGREE = 111320;
double home_latitude = 37.7749, home_longitude = -122.4194;

struct Voices : VoicePort {
    FakeTuner tuner;
    VoiceControl control{tuner};
    uint32_t now = 0;

    Code command(const Command &c) override { return control.apply(c, now); }
    Voice voice() override { return control.voice(); }
    Health health() override { return control.health(); }
};

struct Client {
    int socket = -1;
    FrameReader reader;
    std::vector<uint8_t> waiting;
};

// Fly in circles around home.
struct Orbit {
    double latitude, longitude, track;
    Orbit(double seconds, double radius_m, double speed_ms, double start) {
        double angle = start + seconds * speed_ms / radius_m;
        latitude = home_latitude + radius_m * std::cos(angle) / METRES_PER_DEGREE;
        longitude = home_longitude + radius_m * std::sin(angle) / METRES_PER_DEGREE /
                                         std::cos(home_latitude * M_PI / 180);
        track = std::fmod(angle * 180 / M_PI + 90, 360);
    }
};

void fly_aircraft(FakeAdsbee &module, uint32_t now) {
    char line[200];
    for (int i = 0; i < 8; i++) {
        Orbit at(now / 1000.0, 4000 + 6000 * i, 60 + 20 * i, i);
        bool light = i < 2;
        int altitude = 1500 + 3500 * i, speed = int((60 + 20 * i) * 1.944);
        if (light)
            snprintf(line, sizeof line,
                     "#U:%X,E00006F,SIM%d,1200,1,%.5f,%.5f,%d,%d,%d,%d,0,0,0,A8B8,0,2,%d,0,1",
                     0xF00000 + i, 100 + i, at.latitude, at.longitude, altitude, altitude + 100,
                     int(at.track), speed, -60 - 5 * i);
        else
            snprintf(line, sizeof line,
                     "#A:%X,E0000FF,SIM%d,2%03d,3,%.5f,%.5f,%d,%d,%d,%d,0,0,A8B8,0,2,%d,1,1,4",
                     0xF00000 + i, 100 + i, i, at.latitude, at.longitude, altitude, altitude + 100,
                     int(at.track), speed, -60 - 5 * i);
        module.send(csbee_line(line));
    }
    module.send(csbee_line("#S:3,0,0,0,0,0,0,0,8,0,0"));
}

void fly_drones(Receiver &receiver, uint32_t now) {
    MessageBuffer buffer;
    receiver.on_drone_chip(encode(DroneChipStatus{.radios_ok = true}, buffer), now);
    for (int i = 0; i < 2; i++) {
        Orbit at(now / 1000.0, 150 + 100 * i, 8, i * 2);
        std::array<uint8_t, 3 + 3 * 25> pack{};
        Writer w(pack);
        auto position = [&](double latitude, double longitude) {
            w.u32(uint32_t(int32_t(latitude * 1e7)));
            w.u32(uint32_t(int32_t(longitude * 1e7)));
        };
        w.u8(0xF2), w.u8(25), w.u8(3);
        w.u8(0x02), w.u8(0x12), w.text(i ? "SIMULATEDDRONE2" : "SIMULATEDDRONE1", 23);
        w.u8(0x12), w.u8(at.track >= 180 ? 0x22 : 0x20);
        w.u8(uint32_t(at.track) % 180), w.u8(32), w.u8(0);
        position(at.latitude, at.longitude);
        w.u16(0), w.u16(2200), w.u16(2120), w.bytes(std::array<uint8_t, 6>{});
        w.u8(0x42), w.u8(0);
        position(home_latitude, home_longitude);
        w.bytes(std::array<uint8_t, 8>{}), w.u16(2020), w.bytes(std::array<uint8_t, 5>{});
        DroneFrame frame{.transmitter = {2, 0, 0, 0, 0, uint8_t(i)},
                         .link = i ? Link::WIFI_BEACON : Link::BLUETOOTH_4,
                         .signal_dbm = int8_t(-55 - 10 * i),
                         .messages = w.written()};
        receiver.on_drone_chip(encode(frame, buffer), now);
    }
}

int listen_on(uint16_t port) {
    int server = socket(AF_INET, SOCK_STREAM, 0), yes = 1;
    setsockopt(server, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    sockaddr_in address{};
    address.sin_family = AF_INET;
    address.sin_port = htons(port);
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);  // this computer only
    if (bind(server, reinterpret_cast<sockaddr *>(&address), sizeof address) || listen(server, 4)) {
        perror("skywatch-sim");
        exit(1);
    }
    fcntl(server, F_SETFL, O_NONBLOCK);
    return server;
}

// Returns false when the client has gone.
bool serve(Client &client, size_t number, Receiver &receiver) {
    uint8_t in[512];
    ssize_t got = recv(client.socket, in, sizeof in, 0);
    if (got == 0 || (got < 0 && errno != EAGAIN)) return false;
    for (ssize_t i = 0; i < got; i++) {
        Bytes message = client.reader.take(in[i]);
        if (!message.empty()) receiver.on_command(number, message);
    }
    while (true) {
        if (client.waiting.empty()) {
            MessageBuffer message;
            std::array<uint8_t, MAX_FRAME> frame;
            size_t size = receiver.outbox(number).pull_one(message);
            if (size == 0) return true;
            Bytes framed = encode_frame(Bytes(message).first(size), frame);
            client.waiting.assign(framed.begin(), framed.end());
        }
        ssize_t sent = send(client.socket, client.waiting.data(), client.waiting.size(), 0);
        if (sent < 0) return errno == EAGAIN;
        client.waiting.erase(client.waiting.begin(), client.waiting.begin() + sent);
    }
}

}  // namespace

int main(int argc, char **argv) {
    signal(SIGPIPE, SIG_IGN);
    int port = argc > 1 ? atoi(argv[1]) : 7373;
    if (argc > 3) home_latitude = atof(argv[2]), home_longitude = atof(argv[3]);
    int server = listen_on(uint16_t(port));
    printf("simulated receiver on 127.0.0.1:%d\n", port);
    fflush(stdout);

    Voices voices;
    static Receiver receiver(voices, Hello{.hardware_revision = 'S'});
    FakeAdsbee module;
    Adsbee adsbee(module);
    std::array<Client, Receiver::MAX_CLIENTS> clients;
    Decimator decimator;
    AdpcmEncoder encoder;
    std::array<int16_t, AUDIO_SAMPLES> block;
    size_t block_size = 0;
    double phase = 0;

    adsbee.start(0);
    auto start = std::chrono::steady_clock::now();
    for (uint32_t now = 0;; now += 10) {
        std::this_thread::sleep_until(start + std::chrono::milliseconds(now));
        voices.now = now;
        // Somebody talks for four seconds out of ten, on whatever channel is chosen first.
        bool talking = now % 10000 < 4000;
        if (now % 10000 == 0) voices.tuner.signal_on = voices.tuner.frequency;
        if (!talking) voices.tuner.signal_on = 0;
        if (talking && voices.tuner.signal_on == 0) voices.tuner.signal_on = voices.tuner.frequency;
        if (now % VoiceControl::PERIOD_MS == 0) voices.control.tick(now);
        for (int i = 0; i < 480; i++) {
            phase += 2 * M_PI * (now % 1000 < 500 ? 500 : 700) / 48000;
            int16_t sample;
            if (!decimator.take(int16_t(talking ? 9000 * std::sin(phase) : 0), sample)) continue;
            block[block_size++] = sample;
            if (block_size < block.size()) continue;
            block_size = 0;
            if (!voices.control.open()) continue;
            Audio audio;
            encoder.encode(block, audio);
            receiver.on_audio(audio);
        }
        if (now % 1000 == 0) {
            if (module.reporting()) fly_aircraft(module, now);
            fly_drones(receiver, now);
        }
        for (char c : module.output())
            if (adsbee.take(c, now)) receiver.on_aircraft(adsbee.report(), now);
        adsbee.tick(now);
        receiver.tick(now, adsbee.health());

        int fresh = accept(server, nullptr, nullptr);
        for (size_t i = 0; i < clients.size(); i++) {
            Client &client = clients[i];
            if (client.socket < 0 && fresh >= 0) {
                int yes = 1;
                fcntl(fresh, F_SETFL, O_NONBLOCK);
                setsockopt(fresh, IPPROTO_TCP, TCP_NODELAY, &yes, sizeof yes);
                client = {.socket = std::exchange(fresh, -1)};
                receiver.outbox(i).reset();
            }
            if (client.socket >= 0 && !serve(client, i, receiver)) {
                close(client.socket);
                client = {};
                receiver.outbox(i).reset();
            }
        }
        if (fresh >= 0) close(fresh);  // full
    }
}
