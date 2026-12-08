/* Read-change-write of one string key of <root>/launcher.json (the file the launcher keeps; round 50). */
#ifndef ES_OPT_JSON_H
#define ES_OPT_JSON_H
/* Returns 0 when written; -1 when the file is unreadable as a flat JSON object (it is then left alone) or the write fails.
 * Every other key keeps its value; the write goes to a temporary file that is renamed over the original. */
int es_json_set(const char *root, const char *key, const char *value);
/* Copies the string value of `key` into out ("" when absent or not a string); returns 1 when found. */
int es_json_get(const char *root, const char *key, char *out, int outsz);
#endif
