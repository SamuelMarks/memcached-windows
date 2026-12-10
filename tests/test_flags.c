/**
 * @file test_flags.c
 * @brief Test 32-bit unsigned client flag handling across numeric ranges.
 */

#include "c_harness.h"

/**
 * @brief Verify client flags from 0 through `UINT32_MAX` round-trip intact.
 * @return 0 on pass, 1 on assertion failure.
 */
static int test_flag_ranges(void) {
  struct memcached_srv srv;
  struct memcached_client c;
  static const unsigned int flag_values[] = {0U, 123U, 65535U, 2147483647U,
                                             4294967295U};
  int i;
  int count = (int)(sizeof(flag_values) / sizeof(flag_values[0]));

  TEST_ASSERT(srv_start(&srv, 0, NULL) == TEST_OK);
  TEST_ASSERT(client_connect(&c, srv.port) == TEST_OK);

  for (i = 0; i < count; i++) {
    unsigned int flags = flag_values[i];
    char key[64];
    char resp[64];
    char val[64];
    unsigned int got_flags = 0;

    snprintf(key, sizeof(key), "flag_key_%u", flags);
    TEST_ASSERT(client_set(&c, key, "flagval", 7, flags, 0, resp,
                           sizeof(resp)) == TEST_OK);
    TEST_ASSERT_STR_EQ(resp, "STORED");

    TEST_ASSERT(client_get(&c, key, val, sizeof(val), &got_flags) == TEST_OK);
    TEST_ASSERT_STR_EQ(val, "flagval");
    TEST_ASSERT_INT_EQ(got_flags, flags);
  }

  client_close(&c);
  srv_stop(&srv);
  return 0;
}

int test_flags_run(void) {
  RUN_TEST(test_flag_ranges);
  return 0;
}
