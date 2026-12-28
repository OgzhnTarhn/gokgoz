#include <catch2/catch_test_macros.hpp>
#include <opencv2/core.hpp>

TEST_CASE("derleme ortami", "[build]") { REQUIRE(cv::Mat(2, 2, CV_8UC1).total() == 4); }
