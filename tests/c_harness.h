/**
 * @file c_harness.h
 * @brief Cross-platform C89 test harness and memcached protocol client library.
 */

#ifndef TESTS_C_HARNESS_H
#define TESTS_C_HARNESS_H

#include <ctype.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#if defined(_WIN32) || defined(_MSC_VER)
#ifndef WIN32_LEAN_AND_MEAN
/** @brief Exclude rarely-used services from Windows headers. */
#define WIN32_LEAN_AND_MEAN
#endif
#include <process.h>
#include <windows.h>
#include <winsock2.h>
#include <ws2tcpip.h>
/** @brief Platform-neutral TCP socket handle type. */
typedef SOCKET test_socket_t;
/** @brief Platform-neutral socket address length type. */
typedef int test_socklen_t;
/** @brief Platform-neutral child process handle or PID type. */
typedef HANDLE test_pid_t;
/** @brief Sentinel value representing an invalid or closed socket. */
#define TEST_INVALID_SOCKET INVALID_SOCKET
/** @brief Sentinel value representing an inactive server process handle. */
#define TEST_INVALID_PID NULL
#else
#include <arpa/inet.h>
#include <netinet/in.h>
#include <signal.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
/** @brief Platform-neutral TCP socket descriptor type. */
typedef int test_socket_t;
/** @brief Platform-neutral socket address length type. */
typedef socklen_t test_socklen_t;
/** @brief Platform-neutral child process identifier type. */
typedef pid_t test_pid_t;
/** @brief Sentinel value representing an invalid or closed socket. */
#define TEST_INVALID_SOCKET (-1)
/** @brief Sentinel value representing an inactive server process PID. */
#define TEST_INVALID_PID (-1)
#endif

#if defined(_MSC_VER)
/** @brief Unsigned 64-bit integer type for protocol fields. */
typedef unsigned __int64 test_uint64_t;
/** @brief Unsigned 32-bit integer type for protocol fields. */
typedef unsigned __int32 test_uint32_t;
/** @brief Unsigned 16-bit integer type for protocol fields. */
typedef unsigned __int16 test_uint16_t;
/** @brief Unsigned 8-bit integer type for protocol fields. */
typedef unsigned __int8 test_uint8_t;
#else
#include <stdint.h>
/** @brief Unsigned 64-bit integer type for protocol fields. */
typedef uint64_t test_uint64_t;
/** @brief Unsigned 32-bit integer type for protocol fields. */
typedef uint32_t test_uint32_t;
/** @brief Unsigned 16-bit integer type for protocol fields. */
typedef uint16_t test_uint16_t;
/** @brief Unsigned 8-bit integer type for protocol fields. */
typedef uint8_t test_uint8_t;
#endif

/**
 * @brief Unified typed status and error codes for C test harness operations.
 */
enum test_harness_error {
  /** @brief Operation completed without error. */
  TEST_OK = 0,
  /** @brief Server returned a non-numeric protocol error response. */
  TEST_ERR_PROTOCOL = 1,
  /** @brief Socket or pipe I/O operation failed or hit unexpected EOF. */
  TEST_ERR_IO = -1,
  /** @brief Process creation (`CreateProcessA` or `fork`) failed. */
  TEST_ERR_SPAWN = -2,
  /** @brief Server failed to accept TCP connections before startup deadline. */
  TEST_ERR_TIMEOUT = -3,
  /** @brief Invalid null pointer or zero-length buffer supplied. */
  TEST_ERR_INVALID_ARG = -4,
  /** @brief Requested cache key was not returned by server. */
  TEST_ERR_NOT_FOUND = -5
};

/**
 * @brief Managed memcached child server process descriptor.
 */
struct memcached_srv {
  test_pid_t pid;     /**< Child process handle (Windows) or PID (POSIX). */
  int port;           /**< Bound TCP listening port on 127.0.0.1. */
  char bin_path[512]; /**< Resolved filesystem path to memcached binary. */
  char emulator[256]; /**< Optional cross-compiling emulator command. */
};

/**
 * @brief Buffered TCP client connection to a memcached server.
 */
struct memcached_client {
  test_socket_t sock; /**< Underlying connected TCP socket handle. */
  char buf[16384];    /**< Internal read-ahead receive buffer. */
  size_t buf_len;     /**< Number of valid bytes currently in `buf`. */
  size_t buf_pos;     /**< Current read cursor offset within `buf`. */
};

/**
 * @brief Unpacked memcached binary protocol response packet and payload.
 */
struct bin_response {
  test_uint8_t magic;    /**< Response magic byte (expected 0x81). */
  test_uint8_t opcode;   /**< Command opcode echoed by server. */
  test_uint16_t keylen;  /**< Key length in bytes. */
  test_uint8_t extlen;   /**< Extras length in bytes. */
  test_uint8_t datatype; /**< Protocol datatype byte. */
  test_uint16_t status;  /**< Binary response status code (0x00 = success). */
  test_uint32_t bodylen; /**< Total body length (extras + key + value). */
  test_uint32_t opaque;  /**< Opaque request correlation identifier. */
  test_uint64_t cas;     /**< Compare-and-swap version token. */
  char extras[64];       /**< Null-terminated copy of response extras bytes. */
  char key[256];         /**< Null-terminated copy of response key bytes. */
  char val[8192];        /**< Null-terminated copy of response value bytes. */
};

/** @brief Total number of test cases executed in the current process. */
extern int g_tests_run;
/** @brief Total number of test cases that failed in the current process. */
extern int g_tests_failed;
/** @brief Name of the currently executing test function. */
extern const char *g_current_test_name;

/**
 * @brief Assert that `cond` is non-zero, returning 1 from caller on failure.
 * @param cond Boolean expression to evaluate.
 */
#define TEST_ASSERT(cond)                                                      \
  do {                                                                         \
    if (!(cond)) {                                                             \
      fprintf(stderr, "ASSERTION FAILED: %s (%s:%d)\n", #cond, __FILE__,       \
              __LINE__);                                                       \
      return 1;                                                                \
    }                                                                          \
  } while (0)

/**
 * @brief Assert that `cond` is non-zero with a custom diagnostic message.
 * @param cond Boolean expression to evaluate.
 * @param msg Null-terminated diagnostic string logged on failure.
 */
#define TEST_ASSERT_MSG(cond, msg)                                             \
  do {                                                                         \
    if (!(cond)) {                                                             \
      fprintf(stderr, "ASSERTION FAILED: %s: %s (%s:%d)\n", #cond, (msg),      \
              __FILE__, __LINE__);                                             \
      return 1;                                                                \
    }                                                                          \
  } while (0)

/**
 * @brief Assert that two null-terminated C strings compare equal.
 * @param actual Actual null-terminated string observed.
 * @param expected Expected null-terminated string.
 */
#define TEST_ASSERT_STR_EQ(actual, expected)                                   \
  do {                                                                         \
    if (strcmp((actual), (expected)) != 0) {                                   \
      fprintf(stderr, "ASSERTION FAILED: \"%s\" != \"%s\" (%s:%d)\n",          \
              (actual), (expected), __FILE__, __LINE__);                       \
      return 1;                                                                \
    }                                                                          \
  } while (0)

/**
 * @brief Assert that two integer values compare equal.
 * @param actual Actual integer expression observed.
 * @param expected Expected integer expression.
 */
#define TEST_ASSERT_INT_EQ(actual, expected)                                   \
  do {                                                                         \
    if ((actual) != (expected)) {                                              \
      fprintf(stderr, "ASSERTION FAILED: %ld != %ld (%s:%d)\n",                \
              (long)(actual), (long)(expected), __FILE__, __LINE__);           \
      return 1;                                                                \
    }                                                                          \
  } while (0)

/**
 * @brief Execute a zero-argument test function and print TAP status output.
 * @param test_func Function pointer or identifier returning 0 on pass.
 */
#define RUN_TEST(test_func)                                                    \
  do {                                                                         \
    int _res;                                                                  \
    g_tests_run++;                                                             \
    g_current_test_name = #test_func;                                          \
    _res = test_func();                                                        \
    if (_res == 0) {                                                           \
      printf("ok %d - %s\n", g_tests_run, #test_func);                         \
    } else {                                                                   \
      printf("not ok %d - %s\n", g_tests_run, #test_func);                     \
      g_tests_failed++;                                                        \
    }                                                                          \
    fflush(stdout);                                                            \
  } while (0)

/**
 * @brief Initialize platform networking subsystems (Winsock2 on Windows).
 */
void test_harness_init(void);

/**
 * @brief Sleep for at least the requested number of milliseconds.
 * @param ms Duration to sleep in milliseconds.
 */
void test_sleep_ms(int ms);

/**
 * @brief Discover an available ephemeral TCP port on 127.0.0.1.
 * @return Ephemeral port number, or 11211 as fallback.
 */
int find_free_port(void);

/**
 * @brief Resolve the path to the memcached server executable under test.
 * @return Null-terminated path string from `MEMCACHED_BIN` or platform default.
 */
const char *get_memcached_bin(void);

/**
 * @brief Resolve an optional cross-compiling emulator (such as `wine`).
 * @return Null-terminated emulator command string, or `NULL` if native.
 */
const char *get_memcached_emulator(void);

/**
 * @brief Spawn a memcached child process and wait until its TCP port is ready.
 * @param srv Output server descriptor initialized by this function.
 * @param port Explicit TCP port to bind, or `<= 0` to allocate automatically.
 * @param extra_args Optional space-separated extra CLI flags, or `NULL`.
 * @return `TEST_OK` (0) on readiness, or a negative `test_harness_error` code.
 */
int srv_start(struct memcached_srv *srv, int port, const char *extra_args);

/**
 * @brief Terminate and reap a running memcached child server process.
 * @param srv Server descriptor previously started with `srv_start`.
 */
void srv_stop(struct memcached_srv *srv);

/**
 * @brief Execute a shell command line and capture stdout and exit status.
 * @param cmd_line Null-terminated command string to execute.
 * @param out_buf Optional buffer receiving captured stdout, or `NULL`.
 * @param max_len Capacity of `out_buf` in bytes.
 * @param exit_code Optional output pointer receiving process exit code.
 * @return `TEST_OK` (0) on pipe execution, or negative error code if popen
 * fails.
 */
int run_cmd_capture(const char *cmd_line, char *out_buf, size_t max_len,
                    int *exit_code);

/**
 * @brief Open a TCP client socket connection to `127.0.0.1:port`.
 * @param c Client structure to initialize.
 * @param port Target TCP port on localhost.
 * @return `TEST_OK` (0) on connection, or `TEST_ERR_IO` on failure.
 */
int client_connect(struct memcached_client *c, int port);

/**
 * @brief Close an active client socket connection and reset its read buffer.
 * @param c Client structure to close.
 */
void client_close(struct memcached_client *c);

/**
 * @brief Transmit `len` raw bytes across a connected client socket.
 * @param c Connected client handle.
 * @param data Pointer to source byte buffer.
 * @param len Number of bytes to send.
 * @return `TEST_OK` (0) when all bytes are sent, or `TEST_ERR_IO` on error.
 */
int client_send(struct memcached_client *c, const void *data, size_t len);

/**
 * @brief Transmit a null-terminated C string across a connected client socket.
 * @param c Connected client handle.
 * @param str Null-terminated string to transmit.
 * @return `TEST_OK` (0) on success, or `TEST_ERR_IO` on error.
 */
int client_send_str(struct memcached_client *c, const char *str);

/**
 * @brief Read a single LF-terminated line into `line_buf` (including LF).
 * @param c Connected client handle.
 * @param line_buf Destination character buffer.
 * @param max_len Capacity of `line_buf` including terminating NUL.
 * @return Number of bytes read on success, or negative error code on failure.
 */
int client_readline(struct memcached_client *c, char *line_buf, size_t max_len);

/**
 * @brief Read exactly `count` raw bytes from the buffered client socket.
 * @param c Connected client handle.
 * @param buf Destination buffer of at least `count` bytes.
 * @param count Exact number of bytes to read.
 * @return `TEST_OK` (0) on success, or `TEST_ERR_IO` on EOF/error.
 */
int client_read_bytes(struct memcached_client *c, void *buf, size_t count);

/**
 * @brief Store an item unconditionally via the ASCII `set` command.
 * @param c Connected client handle.
 * @param key Null-terminated cache key.
 * @param val Pointer to value payload bytes.
 * @param val_len Length of `val` in bytes.
 * @param flags 32-bit unsigned client flags stored alongside item.
 * @param exptime Expiration TTL in seconds (0 = never expire).
 * @param resp Optional output buffer for trimmed status line, or `NULL`.
 * @param resp_len Capacity of `resp` in bytes.
 * @return `TEST_OK` (0) on protocol exchange, or negative error code on I/O
 * error.
 */
int client_set(struct memcached_client *c, const char *key, const void *val,
               size_t val_len, unsigned int flags, int exptime, char *resp,
               size_t resp_len);

/**
 * @brief Store an item only if the key does not exist via ASCII `add`.
 * @param c Connected client handle.
 * @param key Null-terminated cache key.
 * @param val Pointer to value payload bytes.
 * @param val_len Length of `val` in bytes.
 * @param flags 32-bit unsigned client flags.
 * @param exptime Expiration TTL in seconds.
 * @param resp Optional output buffer for trimmed status line, or `NULL`.
 * @param resp_len Capacity of `resp` in bytes.
 * @return `TEST_OK` (0) on protocol exchange, or negative error code on I/O
 * error.
 */
int client_add(struct memcached_client *c, const char *key, const void *val,
               size_t val_len, unsigned int flags, int exptime, char *resp,
               size_t resp_len);

/**
 * @brief Store an item only if the key already exists via ASCII `replace`.
 * @param c Connected client handle.
 * @param key Null-terminated cache key.
 * @param val Pointer to value payload bytes.
 * @param val_len Length of `val` in bytes.
 * @param flags 32-bit unsigned client flags.
 * @param exptime Expiration TTL in seconds.
 * @param resp Optional output buffer for trimmed status line, or `NULL`.
 * @param resp_len Capacity of `resp` in bytes.
 * @return `TEST_OK` (0) on protocol exchange, or negative error code on I/O
 * error.
 */
int client_replace(struct memcached_client *c, const char *key, const void *val,
                   size_t val_len, unsigned int flags, int exptime, char *resp,
                   size_t resp_len);

/**
 * @brief Append bytes to an existing item's value via ASCII `append`.
 * @param c Connected client handle.
 * @param key Null-terminated cache key.
 * @param val Pointer to suffix bytes to append.
 * @param val_len Length of `val` in bytes.
 * @param resp Optional output buffer for trimmed status line, or `NULL`.
 * @param resp_len Capacity of `resp` in bytes.
 * @return `TEST_OK` (0) on protocol exchange, or negative error code on I/O
 * error.
 */
int client_append(struct memcached_client *c, const char *key, const void *val,
                  size_t val_len, char *resp, size_t resp_len);

/**
 * @brief Prepend bytes before an existing item's value via ASCII `prepend`.
 * @param c Connected client handle.
 * @param key Null-terminated cache key.
 * @param val Pointer to prefix bytes to prepend.
 * @param val_len Length of `val` in bytes.
 * @param resp Optional output buffer for trimmed status line, or `NULL`.
 * @param resp_len Capacity of `resp` in bytes.
 * @return `TEST_OK` (0) on protocol exchange, or negative error code on I/O
 * error.
 */
int client_prepend(struct memcached_client *c, const char *key, const void *val,
                   size_t val_len, char *resp, size_t resp_len);

/**
 * @brief Conditionally store an item matching `cas_id` via ASCII `cas`.
 * @param c Connected client handle.
 * @param key Null-terminated cache key.
 * @param val Pointer to replacement value bytes.
 * @param val_len Length of `val` in bytes.
 * @param cas_id Expected 64-bit CAS token obtained from `client_gets`.
 * @param flags 32-bit unsigned client flags.
 * @param exptime Expiration TTL in seconds.
 * @param resp Optional output buffer for trimmed status line, or `NULL`.
 * @param resp_len Capacity of `resp` in bytes.
 * @return `TEST_OK` (0) on protocol exchange, or negative error code on I/O
 * error.
 */
int client_cas(struct memcached_client *c, const char *key, const void *val,
               size_t val_len, test_uint64_t cas_id, unsigned int flags,
               int exptime, char *resp, size_t resp_len);

/**
 * @brief Fetch a single key's value and flags via ASCII `gets`/`get`.
 * @param c Connected client handle.
 * @param key Null-terminated cache key to fetch.
 * @param val_out Optional buffer receiving null-terminated value bytes.
 * @param val_max Capacity of `val_out` in bytes.
 * @param flags_out Optional pointer receiving stored 32-bit flags, or `NULL`.
 * @return `TEST_OK` (0) if found, or negative error code on miss or I/O error.
 */
int client_get(struct memcached_client *c, const char *key, char *val_out,
               size_t val_max, unsigned int *flags_out);

/**
 * @brief Fetch a single key's value, flags, and 64-bit CAS token via `gets`.
 * @param c Connected client handle.
 * @param key Null-terminated cache key to fetch.
 * @param val_out Optional buffer receiving null-terminated value bytes.
 * @param val_max Capacity of `val_out` in bytes.
 * @param flags_out Optional pointer receiving stored 32-bit flags, or `NULL`.
 * @param cas_out Optional pointer receiving 64-bit CAS token, or `NULL`.
 * @return `TEST_OK` (0) if found, or negative error code on miss or I/O error.
 */
int client_gets(struct memcached_client *c, const char *key, char *val_out,
                size_t val_max, unsigned int *flags_out,
                test_uint64_t *cas_out);

/**
 * @brief Delete an item by key via ASCII `delete`.
 * @param c Connected client handle.
 * @param key Null-terminated cache key to delete.
 * @param resp Optional output buffer for trimmed response status, or `NULL`.
 * @param resp_len Capacity of `resp` in bytes.
 * @return `TEST_OK` (0) on protocol exchange, or negative error code on I/O
 * error.
 */
int client_delete(struct memcached_client *c, const char *key, char *resp,
                  size_t resp_len);

/**
 * @brief Increment a decimal counter item via ASCII `incr`.
 * @param c Connected client handle.
 * @param key Null-terminated counter key.
 * @param delta Unsigned increment amount.
 * @param new_val Optional pointer receiving parsed post-increment value.
 * @param err_buf Optional buffer receiving non-numeric error line, or `NULL`.
 * @param err_len Capacity of `err_buf` in bytes.
 * @return `TEST_OK` (0) on numeric reply, `TEST_ERR_PROTOCOL` (1) on server
 * error string, or negative code on I/O error.
 */
int client_incr(struct memcached_client *c, const char *key, unsigned int delta,
                test_uint64_t *new_val, char *err_buf, size_t err_len);

/**
 * @brief Decrement a decimal counter item via ASCII `decr`.
 * @param c Connected client handle.
 * @param key Null-terminated counter key.
 * @param delta Unsigned decrement amount.
 * @param new_val Optional pointer receiving parsed post-decrement value.
 * @param err_buf Optional buffer receiving non-numeric error line, or `NULL`.
 * @param err_len Capacity of `err_buf` in bytes.
 * @return `TEST_OK` (0) on numeric reply, `TEST_ERR_PROTOCOL` (1) on server
 * error string, or negative code on I/O error.
 */
int client_decr(struct memcached_client *c, const char *key, unsigned int delta,
                test_uint64_t *new_val, char *err_buf, size_t err_len);

/**
 * @brief Update an item's expiration TTL without fetching it via ASCII `touch`.
 * @param c Connected client handle.
 * @param key Null-terminated cache key.
 * @param exptime New expiration TTL in seconds.
 * @param resp Optional output buffer for trimmed status line, or `NULL`.
 * @param resp_len Capacity of `resp` in bytes.
 * @return `TEST_OK` (0) on protocol exchange, or negative error code on I/O
 * error.
 */
int client_touch(struct memcached_client *c, const char *key, int exptime,
                 char *resp, size_t resp_len);

/**
 * @brief Invalidate all cached items immediately or after `delay` seconds.
 * @param c Connected client handle.
 * @param delay Optional invalidation delay in seconds (`<= 0` for immediate).
 * @param resp Optional output buffer for trimmed status line, or `NULL`.
 * @param resp_len Capacity of `resp` in bytes.
 * @return `TEST_OK` (0) on protocol exchange, or negative error code on I/O
 * error.
 */
int client_flush_all(struct memcached_client *c, int delay, char *resp,
                     size_t resp_len);

/**
 * @brief Query the server's version string via ASCII `version`.
 * @param c Connected client handle.
 * @param ver_out Optional buffer receiving version string without `VERSION `.
 * @param max_len Capacity of `ver_out` in bytes.
 * @return `TEST_OK` (0) on valid `VERSION ` reply, or negative code on error.
 */
int client_version(struct memcached_client *c, char *ver_out, size_t max_len);

/**
 * @brief Construct and send a 24-byte binary protocol request frame and body.
 * @param c Connected client handle.
 * @param opcode Binary protocol command opcode.
 * @param key Optional pointer to key bytes, or `NULL`.
 * @param key_len Length of `key` in bytes.
 * @param val Optional pointer to value payload bytes, or `NULL`.
 * @param val_len Length of `val` in bytes.
 * @param extras Optional pointer to command extras bytes, or `NULL`.
 * @param ext_len Length of `extras` in bytes.
 * @param datatype Protocol datatype byte (usually 0).
 * @param opaque 32-bit opaque correlation identifier.
 * @param cas 64-bit compare-and-swap token.
 * @return `TEST_OK` (0) on full transmission, or `TEST_ERR_IO` on error.
 */
int bin_send(struct memcached_client *c, test_uint8_t opcode, const void *key,
             size_t key_len, const void *val, size_t val_len,
             const void *extras, size_t ext_len, test_uint8_t datatype,
             test_uint32_t opaque, test_uint64_t cas);

/**
 * @brief Receive and decode a 24-byte binary protocol response frame and body.
 * @param c Connected client handle.
 * @param res Output structure populated with decoded header and payload fields.
 * @return `TEST_OK` (0) on full reception, or negative error code on failure.
 */
int bin_recv(struct memcached_client *c, struct bin_response *res);

/** @brief Run the server startup and CLI option validation test suite.
 *  @return 0 after executing suite tests. */
int test_startup_run(void);
/** @brief Run the core ASCII protocol operations test suite.
 *  @return 0 after executing suite tests. */
int test_basic_run(void);
/** @brief Run the ASCII get/set, binary-value, and pipelining test suite.
 *  @return 0 after executing suite tests. */
int test_getset_run(void);
/** @brief Run the 32-bit client flag range preservation test suite.
 *  @return 0 after executing suite tests. */
int test_flags_run(void);
/** @brief Run the compare-and-swap (CAS) optimistic concurrency test suite.
 *  @return 0 after executing suite tests. */
int test_cas_run(void);
/** @brief Run the item TTL `touch` renewal test suite.
 *  @return 0 after executing suite tests. */
int test_touch_run(void);
/** @brief Run the atomic `incr`/`decr` arithmetic test suite.
 *  @return 0 after executing suite tests. */
int test_incrdecr_run(void);
/** @brief Run the item TTL expiration and permanence test suite.
 *  @return 0 after executing suite tests. */
int test_expirations_run(void);
/** @brief Run the immediate and delayed `flush_all` test suite.
 *  @return 0 after executing suite tests. */
int test_flush_all_run(void);
/** @brief Run the server `stats` subcommand reporting test suite.
 *  @return 0 after executing suite tests. */
int test_stats_run(void);
/** @brief Run the malformed and bogus command rejection test suite.
 *  @return 0 after executing suite tests. */
int test_bogus_run(void);
/** @brief Run the ASCII `quit` connection closure test suite.
 *  @return 0 after executing suite tests. */
int test_quit_run(void);
/** @brief Run the repeated key overwrite multiversioning test suite.
 *  @return 0 after executing suite tests. */
int test_multiversioning_run(void);
/** @brief Run the binary protocol request/response test suite.
 *  @return 0 after executing suite tests. */
int test_binary_run(void);
/** @brief Run the maximum key length and oversized item limit test suite.
 *  @return 0 after executing suite tests. */
int test_limits_run(void);
/** @brief Run the meta protocol (`ms`, `mg`, `md`) test suite.
 *  @return 0 after executing suite tests. */
int test_metaget_run(void);
/** @brief Run the dynamic `cache_memlimit` resizing test suite.
 *  @return 0 after executing suite tests. */
int test_dyn_maxbytes_run(void);
/** @brief Run the slab class allocation and `slabs automove` test suite.
 *  @return 0 after executing suite tests. */
int test_slabs_run(void);

#endif /* TESTS_C_HARNESS_H */
