/* The addresses of the edition this host is built for (game/editions/<key>.h; -DES_EDITION=<key>, default kr100).
 * ES_FN(x) / ES_WRAP(x) / ES_REAL(x) name a wrapped guest function from its table entry. */
#pragma once
#include ES_EDITION_HEADER

#define ES_CAT_(a, b) a##b
#define ES_CAT(a, b) ES_CAT_(a, b)
#define ES_WRAP(f) ES_CAT(__wrap_psp_func_, f)
#define ES_REAL(f) ES_CAT(__real_psp_func_, f)
