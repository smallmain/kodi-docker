// Synthetic tests for HDMI arbitration and volume recall. No display,
// sound card, network or real profile is involved.
#include <cassert>
#include <cstdio>
#include <fstream>
#include <unistd.h>
#include <glib.h>
#include "renderers/tv-output.h"
static double initial_volume = -21.0;
#include "tv-volume.h"

int main(int argc, char **argv) {
    assert(argc == 3);
    unsetenv("TV_AIRPLAY_LATENCY");
    assert(tv_lead_time() == 90 * GST_MSECOND);
    assert(setenv("TV_AIRPLAY_LATENCY", "low", 1) == 0);
    assert(tv_lead_time() == 30 * GST_MSECOND);
    int sockets[2];
    assert(socketpair(AF_UNIX, SOCK_STREAM, 0, sockets) == 0);
    char text[32];
    snprintf(text, sizeof(text), "%d", sockets[0]);
    assert(setenv("TV_AUDIO_FD", text, 1) == 0);
    tv_request('A', 1);
    assert(!tv_ready('A', 0));
    char msg;
    assert(read(sockets[1], &msg, 1) == 1 && msg == '+');
    assert(write(sockets[1], "+", 1) == 1);
    assert(tv_ready('A', 0));
    tv_output('A', 0);
    assert(read(sockets[1], &msg, 1) == 1 && msg == '-');
    close(sockets[0]);
    close(sockets[1]);

    const double expected = std::stod(argv[1]);
    const double update = std::stod(argv[2]);
    assert(tv_volume(false, 0) == expected);
    assert(tv_volume(true, 42.0) == expected);
    assert(tv_volume(true, update) == update);
    return 0;
}
