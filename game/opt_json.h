/* Read-change-write of one string key of <root>/launcher.json (the file the launcher keeps; round 50). */
#ifndef ES_OPT_JSON_H
#define ES_OPT_JSON_H
/* Returns 0 when written; -1 when the file is unreadable as a flat JSON object (it is then left alone) or the write fails.
 * Every other key keeps its value; the write goes to a temporary file that is renamed over the original. */
int es_json_set(const char *root, const char *key, const char *value);
/* The same with a value written as it is (true, false, a number), not as a string (the launcher's unlock options are booleans). */
int es_json_set_raw(const char *root, const char *key, const char *raw);
/* Copies the value of `key` (a string without its quotes; true, false or a number as text) into out ("" when absent); returns 1 when found. */
int es_json_get(const char *root, const char *key, char *out, int outsz);
#endif
