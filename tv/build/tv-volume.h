// Included by uxplay.cpp after option processing functions. The AirPlay
// slider uses -30..0 dB, with a separate -144 mute value.
#include <mutex>
static std::mutex tv_volume_lock;

static bool tv_valid_volume(double value) {
    return (value >= -30.0 && value <= 0.0) || value == -144.0;
}

static double tv_load_volume() {
    const char *path = getenv("TV_VOLUME_FILE");
    double value = initial_volume;
    if (path) {
        std::ifstream stream(path);
        double saved;
        if (stream >> saved && tv_valid_volume(saved)) value = saved;
    }
    return value;
}

static double tv_volume(bool update, double value) {
    std::lock_guard<std::mutex> lock(tv_volume_lock);
    static double current = tv_load_volume();
    if (update && tv_valid_volume(value) && current != value) {
        current = value;
        const char *path = getenv("TV_VOLUME_FILE");
        if (path) {
            char text[G_ASCII_DTOSTR_BUF_SIZE];
            g_ascii_dtostr(text, sizeof(text), value);
            if (!g_file_set_contents(path, text, -1, NULL))
                g_warning("Could not save the AirPlay volume");
        }
    }
    return current;
}
