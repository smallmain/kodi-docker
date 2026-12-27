// Notify the local display supervisor only when an output actually needs HDMI.
// The two renderers use independent socket pairs. No network listener is involved.
#include <poll.h>
#include <stdlib.h>
#include <sys/socket.h>
static int tv_fd(char kind) {
    const char *fd_env = getenv(kind == 'V' ? "TV_VIDEO_FD" : "TV_AUDIO_FD");
    return fd_env ? atoi(fd_env) : -1;
}

static void tv_request(char kind, int acquire) {
    int fd = tv_fd(kind);
    if (fd < 0) return;
    char request = acquire ? '+' : '-';
    if (send(fd, &request, 1, MSG_NOSIGNAL) != 1) _Exit(81);
}

static int tv_ready(char kind, int wait_ms) {
    int fd = tv_fd(kind);
    if (fd < 0) return 1;
    struct pollfd pfd = {fd, POLLIN, 0};
    char response;
    int ready = poll(&pfd, 1, wait_ms);
    if (ready == 0 && !wait_ms) return 0;
    if (ready < 1 || recv(fd, &response, 1, 0) != 1 || response != '+')
        _Exit(82);
    return 1;
}

static void tv_output(char kind, int acquire) {
    tv_request(kind, acquire);
    if (acquire) tv_ready(kind, 12000);
}

// Use the local NTP estimate on both pipelines. Their GStreamer base times
// differ because the two sinks acquire HDMI independently. Discard a stale
// clock mapping after a pause or a multi-second display handover.
#include <gst/gst.h>
static inline gint64 tv_lead_time(void) {
    return (g_strcmp0(getenv("TV_AIRPLAY_LATENCY"), "low") == 0 ? 30 : 90) * GST_MSECOND;
}

static GstClockTime tv_pts(GstElement *source, guint64 local_ntp) {
    const guint64 now = (guint64) g_get_real_time() * 1000;
    GstClockTime running = gst_element_get_current_running_time(source);
    if (!GST_CLOCK_TIME_IS_VALID(running)) running = 0;
    gint64 delta = 0;
    if (local_ntp >= now - 200 * GST_MSECOND && local_ntp <= now + 350 * GST_MSECOND)
        delta = (gint64) local_ntp - (gint64) now;
    const gint64 target = (gint64) running + delta + tv_lead_time();
    return target > 0 ? (GstClockTime) target : 0;
}

// Opt-in numeric counters. No frame data or stream metadata is retained.
static inline void tv_counts(GstElement *pipeline, guint64 received, gint64 *last) {
    const gint64 now = g_get_monotonic_time();
    if (now - *last < 5 * G_USEC_PER_SEC) return;
    *last = now;
    const char *names[] = {"tv_decoded", "kmssink_h264"};
    const char *fields[] = {"num-buffers", "rendered"};
    guint64 counts[] = {0, 0};
    for (int i = 0; i < 2; ++i) {
        GstElement *elem = gst_bin_get_by_name(GST_BIN(pipeline), names[i]);
        if (!elem) return;
        GstStructure *stats = NULL;
        g_object_get(elem, "stats", &stats, NULL);
        if (stats) {
            gst_structure_get_uint64(stats, fields[i], &counts[i]);
            gst_structure_free(stats);
        }
        gst_object_unref(elem);
    }
    guint pending = 0;
    GstElement *queue = gst_bin_get_by_name(GST_BIN(pipeline), "tv_pending");
    if (queue) {
        g_object_get(queue, "current-level-buffers", &pending, NULL);
        gst_object_unref(queue);
    }
    g_printerr("[frames] input=%" G_GUINT64_FORMAT " decoded=%" G_GUINT64_FORMAT
               " rendered=%" G_GUINT64_FORMAT " pending=%u\n", received, counts[0], counts[1], pending);
}
