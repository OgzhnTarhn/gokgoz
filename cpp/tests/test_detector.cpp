#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include <algorithm>
#include <cmath>
#include <string>
#include <vector>

#include "gokgoz/detector.hpp"

namespace {

constexpr int R = 6;
constexpr int C = 8;
constexpr float BG = -20.0f;

struct Grid {
    std::vector<float> data;

    Grid() : data(3 * R * C, 0.0f) {
        for (int i = 0; i < R * C; ++i) {
            data[i] = BG;
        }
    }

    float& heat(int r, int c) { return data[r * C + c]; }
    float& dx(int r, int c) { return data[R * C + r * C + c]; }
    float& dy(int r, int c) { return data[2 * R * C + r * C + c]; }
};

double sigmoid(double x) { return 1.0 / (1.0 + std::exp(-x)); }

}  // namespace

TEST_CASE("decode konum ve ofset") {
    Grid g;
    g.heat(2, 3) = 4.0f;
    g.dx(2, 3) = 0.25f;
    g.dy(2, 3) = -0.5f;
    auto d = gokgoz::decode(g.data.data(), R, C, 50, 0.01);
    REQUIRE(d.size() == 1);
    CHECK(d[0].x == Catch::Approx(15.0));
    CHECK(d[0].y == Catch::Approx(8.0));
    CHECK(d[0].score == Catch::Approx(sigmoid(4.0)).epsilon(1e-5));
}

TEST_CASE("decode 3x3 bastirma") {
    Grid g;
    g.heat(2, 3) = 4.0f;
    g.heat(3, 4) = 3.0f;  // komsu, bastirilir
    g.heat(2, 5) = 3.5f;  // uzak, kalir
    auto d = gokgoz::decode(g.data.data(), R, C, 50, 0.01);
    REQUIRE(d.size() == 2);
    CHECK(d[0].x == Catch::Approx((3 + 0.5) * 4.0));
    CHECK(d[0].y == Catch::Approx((2 + 0.5) * 4.0));
    CHECK(d[1].x == Catch::Approx((5 + 0.5) * 4.0));
    CHECK(d[1].y == Catch::Approx((2 + 0.5) * 4.0));
}

TEST_CASE("decode k siniri ve sira") {
    Grid g;
    g.heat(0, 0) = 5.0f;
    g.heat(0, 4) = 4.0f;
    g.heat(4, 0) = 3.0f;
    g.heat(4, 4) = 2.0f;
    auto all = gokgoz::decode(g.data.data(), R, C, 50, 0.01);
    REQUIRE(all.size() == 4);
    CHECK(all[0].score == Catch::Approx(sigmoid(5.0)).epsilon(1e-5));
    CHECK(all[1].score == Catch::Approx(sigmoid(4.0)).epsilon(1e-5));
    CHECK(all[2].score == Catch::Approx(sigmoid(3.0)).epsilon(1e-5));
    CHECK(all[3].score == Catch::Approx(sigmoid(2.0)).epsilon(1e-5));

    auto top2 = gokgoz::decode(g.data.data(), R, C, 2, 0.01);
    REQUIRE(top2.size() == 2);
    CHECK(top2[0].x == Catch::Approx(0.5 * 4.0));
    CHECK(top2[0].y == Catch::Approx(0.5 * 4.0));
    CHECK(top2[1].x == Catch::Approx(4.5 * 4.0));
    CHECK(top2[1].y == Catch::Approx(0.5 * 4.0));
}

TEST_CASE("decode min_score") {
    Grid g;
    g.heat(2, 2) = 0.0f;  // sigmoid 0.5
    auto low = gokgoz::decode(g.data.data(), R, C, 50, 0.6);
    CHECK(low.empty());
    auto high = gokgoz::decode(g.data.data(), R, C, 50, 0.4);
    REQUIRE(high.size() == 1);
    CHECK(high[0].score == Catch::Approx(0.5).epsilon(1e-5));
}

TEST_CASE("decode esitlik korunur ve satir sirasi") {
    Grid g;
    g.heat(2, 2) = 3.0f;
    g.heat(2, 3) = 3.0f;
    auto d = gokgoz::decode(g.data.data(), R, C, 50, 0.01);
    REQUIRE(d.size() == 2);
    CHECK(d[0].x == Catch::Approx((2 + 0.5) * 4.0));
    CHECK(d[1].x == Catch::Approx((3 + 0.5) * 4.0));
    CHECK(d[0].score == Catch::Approx(d[1].score));
}

TEST_CASE("decode kenar ve kose tepeleri") {
    Grid g;
    g.heat(0, 0) = 4.0f;
    g.heat(5, 7) = 3.0f;
    auto d = gokgoz::decode(g.data.data(), R, C, 50, 0.01);
    REQUIRE(d.size() == 2);
    CHECK(d[0].x == Catch::Approx(0.5 * 4.0));
    CHECK(d[0].y == Catch::Approx(0.5 * 4.0));
    CHECK(d[1].x == Catch::Approx(7.5 * 4.0));
    CHECK(d[1].y == Catch::Approx(5.5 * 4.0));
}

TEST_CASE("Detector eksik model dosyasi") {
    const std::string path = "/nonexistent/model.onnx";
    bool thrown = false;
    try {
        gokgoz::Detector det(path);
    } catch (const std::runtime_error& e) {
        thrown = true;
        CHECK(std::string(e.what()).find(path) != std::string::npos);
    }
    CHECK(thrown);
}

TEST_CASE("yerel kontrast dogrudan hesapla ayni, kesit disi pikseller karismaz") {
    cv::Mat big(60, 90, CV_8UC1);
    for (int r = 0; r < big.rows; ++r) {
        for (int c = 0; c < big.cols; ++c) {
            big.at<uchar>(r, c) = static_cast<uchar>((r * 37 + c * 91 + r * c) % 256);
        }
    }
    const cv::Mat g = big(cv::Rect(0, 0, 80, 48));
    const cv::Mat got = gokgoz::local_contrast(g);
    REQUIRE(got.type() == CV_32FC1);
    double worst = 0.0;
    for (int r = 0; r < g.rows; ++r) {
        for (int c = 0; c < g.cols; ++c) {
            double sum = 0.0;
            int n = 0;
            for (int y = std::max(0, r - 15); y <= std::min(g.rows - 1, r + 15); ++y) {
                for (int x = std::max(0, c - 15); x <= std::min(g.cols - 1, c + 15); ++x, ++n) {
                    sum += g.at<uchar>(y, x);
                }
            }
            const double want = (g.at<uchar>(r, c) - sum / n) * 8.0 / 255.0;
            worst = std::max(worst, std::abs(want - static_cast<double>(got.at<float>(r, c))));
        }
    }
    CHECK(worst < 1e-5);
}
