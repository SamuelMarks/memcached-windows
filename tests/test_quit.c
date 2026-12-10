/**
 * @file test_quit.c
 * @brief Test ASCII `quit` command clean connection termination.
 */

#include "c_harness.h"

/**
 * @brief Verify sending `quit` on a fresh connection causes server EOF.
 * @return 0 on pass, 1 on assertion failure.
 */
static int test_quit_command(void) {
  struct memcached_srv srv;
  struct memcached_client c;
  char buf[128];
  int n;

  TEST_ASSERT(srv_start(&srv, 0, NULL) == TEST_OK);
  TEST_ASSERT(client_connect(&c, srv.port) == TEST_OK);

  TEST_ASSERT(client_send_str(&c, "quit\r\n") == TEST_OK);

#if defined(_WIN32) || defined(_MSC_VER)
  n = recv(c.sock, buf, (int)sizeof(buf), 0);
#else
  n = (int)recv(c.sock, buf, sizeof(buf), 0);
#endif
  TEST_ASSERT(n <= 0);

  client_close(&c);
  srv_stop(&srv);
  return 0;
}

/**
 * @brief Verify sending `quit` after `set` and `get` operations causes server
 * EOF.
 * @return 0 on pass, 1 on assertion failure.
 */
static int test_quit_after_operations(void) {
  struct memcached_srv srv;
  struct memcached_client c;
  char resp[64];
  char val[64];
  char buf[128];
  int n;

  TEST_ASSERT(srv_start(&srv, 0, NULL) == TEST_OK);
  TEST_ASSERT(client_connect(&c, srv.port) == TEST_OK);

  TEST_ASSERT(client_set(&c, "qkey", "qval", 4, 0, 0, resp, sizeof(resp)) ==
              TEST_OK);
  TEST_ASSERT_STR_EQ(resp, "STORED");

  TEST_ASSERT(client_get(&c, "qkey", val, sizeof(val), NULL) == TEST_OK);
  TEST_ASSERT_STR_EQ(val, "qval");

  TEST_ASSERT(client_send_str(&c, "quit\r\n") == TEST_OK);

#if defined(_WIN32) || defined(_MSC_VER)
  n = recv(c.sock, buf, (int)sizeof(buf), 0);
#else
  n = (int)recv(c.sock, buf, sizeof(buf), 0);
#endif
  TEST_ASSERT(n <= 0);

  client_close(&c);
  srv_stop(&srv);
  return 0;
}

int test_quit_run(void) {
  RUN_TEST(test_quit_command);
  RUN_TEST(test_quit_after_operations);
  return 0;
}
