/* emotionalsense -- YUV420 planar -> ABGR8888, the colour conversion of the game's sceMpegAvcCsc. */
#ifndef ES_AVC_CSC_H
#define ES_AVC_CSC_H

#include <stdint.h>

/* Convert the region (x0, y0, w, h) of a planar 4:2:0 picture (luma `fw` x `fh`, chroma half of
 * that, each plane with its own pitch) to ABGR8888 (R in the low byte, as the PSP's 8888
 * framebuffer) into dst, `stride_px` pixels per row. `full` = JPEG full range, else BT.601
 * limited range. Pixels outside the picture are opaque black. */
void avc_csc_420(const uint8_t *py, int ys, const uint8_t *pu, int us, const uint8_t *pv, int vs,
                 int fw, int fh, int full, uint32_t *dst, int stride_px, int x0, int y0, int w, int h);

#endif
