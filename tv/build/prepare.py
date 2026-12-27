"""Give the player and the receiver exclusive access to the TV in turn."""
from pathlib import Path
def edit(src, a,b):
    if src.count(a)!=1:
        raise ValueError(a)
    return src.replace(a,b)
v=Path('renderers/video_renderer.c')
s=edit(v.read_text(),'#include "video_renderer.h"','#include "video_renderer.h"\n#include "tv-output.h"')
s=edit(s,'        gst_element_set_state (renderer_type[i]->pipeline, GST_STATE_READY);','''        if (!hls_video && getenv("TV_VIDEO_FD")) continue;
        gst_element_set_state (renderer_type[i]->pipeline, GST_STATE_READY);''')
s=edit(s,'        gst_element_set_state (renderer_type[i]->pipeline, GST_STATE_PAUSED);','''        if (getenv("TV_VIDEO_FD")) continue;
        gst_element_set_state (renderer_type[i]->pipeline, GST_STATE_PAUSED);''')
s=edit(s,'    renderer = renderer_used;','''    tv_output('V', 1);
    renderer = renderer_used;''')
s=edit(s,'        //gst_element_set_state (renderer->playbin, GST_STATE_NULL);',"""        tv_output('V', 0);""")
s=edit(s,'\n}\n\nstatic void get_stream_status_name','''\n    tv_output('V', 0);
}

static void get_stream_status_name''')
v.write_text(s)
a=Path('renderers/audio_renderer.c')
s=edit(a.read_text(),'#include "audio_renderer.h"','#include "audio_renderer.h"\n#include "tv-output.h"')
s=edit(s,'    get_renderer_type(ct, &id);',"""    get_renderer_type(ct, &id);
    if (id >= 0 && !renderer) tv_output('A', 1);""")
s=edit(s,'        renderer = NULL;\n    }\n}\n\nstatic void get_renderer_type',"""        renderer = NULL;
        tv_output('A', 0);
    }
}

static void get_renderer_type""")
a.write_text(s)

# Both pipelines receive an estimate of the same local presentation time.
# Avoid adding the sender clock offset repeatedly on delayed first frames.
s=edit(v.read_text(), '    if (sync) {\n        if (pts >= gst_video_pipeline_base_time)', '''    if (sync && getenv("TV_VIDEO_FD") && renderer) {
        pts = tv_pts(renderer->appsrc, *ntp_time);
    } else if (sync) {
        if (pts >= gst_video_pipeline_base_time)''')
v.write_text(s)
s=edit(a.read_text(), '    if (sync) {\n        if (pts >= gst_audio_pipeline_base_time)', '''    if (sync && getenv("TV_AUDIO_FD") && renderer) {
        pts = tv_pts(renderer->appsrc, *ntp_time);
    } else if (sync) {
        if (pts >= gst_audio_pipeline_base_time)''')
a.write_text(s)
u=Path('uxplay.cpp')
s=edit(u.read_text(), 'extern "C" double audio_set_client_volume(void *cls) {\n    return initial_volume;', '''#include "tv-volume.h"
extern "C" double audio_set_client_volume(void *cls) {
    return tv_volume(false, 0.0);''')
s=edit(s,'    double db, db_flat, frac, gst_volume;', '''    if (!tv_valid_volume(volume)) return;
    tv_volume(true, volume);
    double db, db_flat, frac, gst_volume;''')
s=edit(s,'      audio_renderer_start(ct);','''      audio_renderer_start(ct);
      // Set the actual gain even if the sender never sends SET_PARAMETER.
      audio_set_volume(cls, (float) audio_set_client_volume(cls));''')
s=edit(s, '        audio_renderer_render_buffer(data->data,', '''        if (data->ct == 8 || data->ct == 4)
            data->ntp_time_remote = data->ntp_time_local;
        audio_renderer_render_buffer(data->data,''')
s=edit(s,'        int count = 0;\n        uint64_t pts_mismatch = 0;', '''        if (getenv("TV_VIDEO_FD")) {
            uint64_t local = data->ntp_time_local;
            video_renderer_render_buffer(data->data, &(data->data_len), &(data->nal_count), &local);
            return;
        }
        int count = 0;
        uint64_t pts_mismatch = 0;''')
u.write_text(s)

s=edit(v.read_text(), 'struct video_renderer_s {', '''struct video_renderer_s {
    guint64 tv_received;
    gint64 tv_last_stats;''')
i=s.index('uint64_t video_renderer_render_buffer(')
s=s[:i]+edit(s[i:],'        gst_app_src_push_buffer (GST_APP_SRC(renderer->appsrc), buffer);','''        gst_app_src_push_buffer (GST_APP_SRC(renderer->appsrc), buffer);
        if (g_strcmp0(getenv("TV_FRAME_STATS"), "1") == 0)
            tv_counts(renderer->pipeline, ++renderer->tv_received, &renderer->tv_last_stats);''')
v.write_text(s)
