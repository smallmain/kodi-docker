// Exercise the patched receive queue with synthetic sequence numbers.
// Use the real ring layout without a network, codec, or sound device.
#include "lib/raop_buffer.c"

static void packet(raop_buffer_t *q, unsigned short seq) {
    raop_buffer_entry_t *entry = &q->entries[seq % RAOP_BUFFER_LENGTH];
    assert(!entry->filled);
    entry->filled = 1;
    entry->seqnum = seq;
    entry->payload_data = malloc(1);
    assert(entry->payload_data);
    if (seqnum_cmp(seq, q->last_seqnum) > 0) q->last_seqnum = seq;
}

static int take(raop_buffer_t *q, int no_resend) {
    unsigned int len;
    uint32_t timestamp;
    unsigned short seq;
    void *data = raop_buffer_dequeue(q, &len, &timestamp, &seq, no_resend);
    if (!data) return -1;
    free(data);
    return seq;
}

int main(void) {
    raop_buffer_t q = {0};
    // A retransmission within the reorder window still plays first.
    raop_buffer_flush(&q, 42);
    packet(&q, 43);
    packet(&q, 44);
    assert(take(&q, 0) == -1);
    packet(&q, 42);
    for (int i = 42; i <= 44; ++i) assert(take(&q, 0) == i);
    assert(take(&q, 0) == -1);

    // A lost packet just before wrap must not stall ~2.8 seconds.
    raop_buffer_flush(&q, 65533);
    packet(&q, 65534);
    packet(&q, 65535);
    packet(&q, 0);
    assert(take(&q, 0) == -1);
    packet(&q, 1);
    assert(take(&q, 0) == 65534);
    assert(take(&q, 0) == 65535);
    assert(take(&q, 0) == 0);
    assert(take(&q, 0) == 1);
    assert(take(&q, 0) == -1);

    // A long pause, no resend support, and a flush while waiting.
    packet(&q, 177);
    assert(take(&q, 0) == 177);
    packet(&q, 179);
    assert(take(&q, 1) == 179);
    packet(&q, 181);
    assert(take(&q, 0) == -1);
    raop_buffer_flush(&q, 800);
    assert(take(&q, 0) == -1);
    packet(&q, 800);
    assert(take(&q, 0) == 800);
    return 0;
}
