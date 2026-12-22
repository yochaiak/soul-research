/* Exact FTS phrase incidence from a read-only SQLite snapshot. */
#include <sqlite3.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

#define MAX_TERMS 32
#define MAX_DOCUMENTS 24576
#define MAX_PASSAGES 4000000

static void match_bits(const Fts5ExtensionApi *api, Fts5Context *fts,
                       sqlite3_context *result, int n, sqlite3_value **args) {
    int width = api->xPhraseCount(fts);
    if (n != 2 || sqlite3_value_int(args[0]) != width || width < 1 || width > MAX_TERMS) {
        sqlite3_result_error(result, "unexpected phrase layout", -1);
        return;
    }
    uint32_t bits = 0;
    if (sqlite3_value_int(args[1])) {
        int instances = 0;
        int rc = api->xInstCount(fts, &instances);
        for (int i = 0; rc == SQLITE_OK && i < instances; ++i) {
            int phrase, column, offset;
            rc = api->xInst(fts, i, &phrase, &column, &offset);
            if (rc == SQLITE_OK && (phrase < 0 || phrase >= width)) rc = SQLITE_CORRUPT;
            if (rc == SQLITE_OK) bits |= UINT32_C(1) << phrase;
        }
        if (rc != SQLITE_OK) {
            sqlite3_result_error_code(result, rc);
            return;
        }
    } else {
        for (int phrase = 0; phrase < width; ++phrase) {
            Fts5PhraseIter iterator;
            int column, offset;
            int rc = api->xPhraseFirst(fts, phrase, &iterator, &column, &offset);
            if (rc != SQLITE_OK) {
                sqlite3_result_error_code(result, rc);
                return;
            }
            if (column >= 0) bits |= UINT32_C(1) << phrase;
        }
    }
    sqlite3_result_int64(result, bits);
}

static int prepare(sqlite3 *db, sqlite3_stmt **stmt, const char *sql) {
    return sqlite3_prepare_v2(db, sql, -1, stmt, NULL);
}

static int register_bits(sqlite3 *db) {
    sqlite3_stmt *stmt = NULL;
    fts5_api *api = NULL;
    int rc = prepare(db, &stmt, "SELECT fts5(?1)");
    if (rc == SQLITE_OK) rc = sqlite3_bind_pointer(stmt, 1, &api, "fts5_api_ptr", NULL);
    if (rc == SQLITE_OK) rc = sqlite3_step(stmt) == SQLITE_ROW ? SQLITE_OK : SQLITE_ERROR;
    sqlite3_finalize(stmt);
    if (rc != SQLITE_OK || !api) return SQLITE_ERROR;
    return api->xCreateFunction(api, "so_posting_bits", NULL, match_bits, NULL);
}

static int match_stamp(sqlite3 *db, const char *stamp) {
    sqlite3_stmt *stmt = NULL;
    int rc = prepare(db, &stmt, "SELECT stamp FROM snapshot LIMIT 2");
    if (rc == SQLITE_OK) {
        rc = SQLITE_MISMATCH;
        if (sqlite3_step(stmt) == SQLITE_ROW) {
            const unsigned char *actual = sqlite3_column_text(stmt, 0);
            if (actual && strcmp((const char *)actual, stamp) == 0 && sqlite3_step(stmt) == SQLITE_DONE)
                rc = SQLITE_OK;
        }
    }
    sqlite3_finalize(stmt);
    return rc;
}

struct projection {
    size_t count, width, doc_bytes, passage_bytes;
    const uint32_t *docs, *offsets;
    uint8_t *doc_vectors, *passage_vectors;
    uint32_t *rows_per_phrase;
};

static int rows(sqlite3_stmt *stmt, struct projection *p, uint32_t constant_mask) {
    size_t rank = 0;
    uint64_t last = 0;
    int rc;
    while ((rc = sqlite3_step(stmt)) == SQLITE_ROW) {
        sqlite3_int64 signed_row = sqlite3_column_int64(stmt, 0);
        if (signed_row <= 0 || (uint64_t)signed_row <= last) return SQLITE_CORRUPT;
        last = (uint64_t)signed_row;
        uint32_t doc = (uint32_t)(last >> 32);
        uint32_t ordinal = (uint32_t)last;
        while (rank < p->count && p->docs[rank] < doc) ++rank;
        if (rank == p->count || p->docs[rank] != doc || ordinal == 0 ||
            ordinal > p->offsets[rank+1] - p->offsets[rank]) return SQLITE_CORRUPT;
        uint32_t passage = p->offsets[rank] + ordinal - 1U;
        uint32_t bits = constant_mask ? constant_mask : (uint32_t)sqlite3_column_int64(stmt, 1);
        if (!bits) return SQLITE_CORRUPT;
        while (bits) {
            unsigned phrase = (unsigned)__builtin_ctz(bits);
            if (phrase >= p->width) return SQLITE_CORRUPT;
            p->doc_vectors[phrase*p->doc_bytes + rank/8] |= 1U << (rank%8);
            p->passage_vectors[phrase*p->passage_bytes + passage/8] |= 1U << (passage%8);
            ++p->rows_per_phrase[phrase];
            bits &= bits-1;
        }
    }
    return rc == SQLITE_DONE ? SQLITE_OK : rc;
}

int so_collect(const char *path, const char *stamp, const char *const *phrases,
               const char *union_query, size_t width, const uint32_t *docs,
               const uint32_t *offsets, size_t count, int mode,
               uint8_t *doc_vectors, uint8_t *passage_vectors,
               uint32_t *rows_per_phrase) {
    if (width == 0 || width > MAX_TERMS || count == 0 || count > MAX_DOCUMENTS ||
        offsets[0] != 0 || offsets[count] == 0 || offsets[count] > MAX_PASSAGES ||
        mode < 0 || mode > 2) return SQLITE_MISUSE;
    for (size_t i = 0; i < count; ++i) {
        if (!docs[i] || (i && docs[i-1] >= docs[i]) || offsets[i] > offsets[i+1])
            return SQLITE_MISUSE;
    }
    struct projection p = {count, width, (count+7)/8, (offsets[count]+7)/8,
                           docs, offsets, doc_vectors, passage_vectors, rows_per_phrase};
    memset(doc_vectors, 0, width*p.doc_bytes);
    memset(passage_vectors, 0, width*p.passage_bytes);
    memset(rows_per_phrase, 0, width*sizeof(*rows_per_phrase));

    sqlite3 *db = NULL;
    sqlite3_stmt *stmt = NULL;
    int rc = sqlite3_open_v2(path, &db, SQLITE_OPEN_READONLY, NULL);
    if (rc == SQLITE_OK) rc = sqlite3_exec(db, "PRAGMA trusted_schema=OFF; PRAGMA query_only=ON; BEGIN", NULL, NULL, NULL);
    if (rc == SQLITE_OK) rc = match_stamp(db, stamp);
    if (rc != SQLITE_OK) goto done;
    if (mode == 0) {
        rc = prepare(db, &stmt, "SELECT rowid FROM terms WHERE terms MATCH ?1 ORDER BY rowid");
        for (size_t i = 0; rc == SQLITE_OK && i < width; ++i) {
            rc = sqlite3_bind_text(stmt, 1, phrases[i], -1, SQLITE_STATIC);
            if (rc == SQLITE_OK) rc = rows(stmt, &p, UINT32_C(1) << i);
            if (rc == SQLITE_OK) rc = sqlite3_reset(stmt);
        }
    } else {
        rc = register_bits(db);
        if (rc == SQLITE_OK)
            rc = prepare(db, &stmt, "SELECT rowid, so_posting_bits(terms, ?2, ?3) FROM terms WHERE terms MATCH ?1 ORDER BY rowid");
        if (rc == SQLITE_OK) rc = sqlite3_bind_text(stmt, 1, union_query, -1, SQLITE_STATIC);
        if (rc == SQLITE_OK) rc = sqlite3_bind_int(stmt, 2, (int)width);
        if (rc == SQLITE_OK) rc = sqlite3_bind_int(stmt, 3, mode == 2);
        if (rc == SQLITE_OK) rc = rows(stmt, &p, 0);
    }
done:
    sqlite3_finalize(stmt);
    sqlite3_close(db);
    return rc;
}

const char *so_sqlite_version(void) { return sqlite3_libversion(); }
