#ifndef ES_LANE_H
#define ES_LANE_H
#include <stdint.h>
void es_lane_exact(int on);          /* mark the lane's quads with their exact place (high fps); may change while the game runs */
void es_lane_begin(uint32_t judge);  /* around the draw of the notes (av_offset.c) */
void es_lane_end(void);
#endif
