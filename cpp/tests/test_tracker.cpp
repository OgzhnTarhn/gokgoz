#include <catch2/catch_test_macros.hpp>
#include <nlohmann/json.hpp>

#include <array>
#include <cmath>
#include <fstream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

#include "gokgoz/tracker.hpp"

namespace {

using json = nlohmann::json;

struct RefTrack {
    int id = 0;
    Eigen::Vector4d x = Eigen::Vector4d::Zero();
    Eigen::Matrix4d P = Eigen::Matrix4d::Zero();
    int hits = 0;
    int age = 0;
    double last_t = 0.0;
    double nis = std::numeric_limits<double>::quiet_NaN();
};

struct RefStep {
    double t = 0.0;
    std::vector<Eigen::Vector2d> det;
    std::vector<RefTrack> tracks;
};

struct RefCase {
    std::array<double, 8> p{};
    std::vector<RefStep> steps;
};

std::vector<RefCase> load_cases() {
    std::ifstream in(std::string(TEST_DATA_DIR) + "/tracker.json");
    REQUIRE(in.good());
    json j;
    in >> j;
    std::vector<RefCase> out;
    for (const auto& c : j) {
        RefCase k;
        for (int i = 0; i < 8; ++i) k.p[static_cast<size_t>(i)] = c["p"][i].get<double>();
        for (const auto& s : c["steps"]) {
            RefStep st;
            st.t = s["t"].get<double>();
            for (const auto& d : s["det"]) {
                st.det.emplace_back(d[0].get<double>(), d[1].get<double>());
            }
            for (const auto& tr : s["tracks"]) {
                RefTrack rt;
                rt.id = tr["id"].get<int>();
                for (int i = 0; i < 4; ++i) rt.x[i] = tr["x"][i].get<double>();
                for (int i = 0; i < 16; ++i) {
                    rt.P(i / 4, i % 4) = tr["P"][i].get<double>();
                }
                rt.hits = tr["hits"].get<int>();
                rt.age = tr["age"].get<int>();
                rt.last_t = tr["last_t"].get<double>();
                if (tr["nis"].is_null()) {
                    rt.nis = std::numeric_limits<double>::quiet_NaN();
                } else {
                    rt.nis = tr["nis"].get<double>();
                }
                st.tracks.push_back(rt);
            }
            k.steps.push_back(st);
        }
        out.push_back(k);
    }
    return out;
}

}  // namespace

TEST_CASE("tracker veri dosyasi", "[tracker]") {
    const auto cases = load_cases();
    REQUIRE(!cases.empty());
    for (const auto& c : cases) {
        const gokgoz::Camera cam(c.p);
        gokgoz::Tracker tracker(cam);
        for (const auto& st : c.steps) {
            const auto got = tracker.step(st.t, st.det);
            REQUIRE(got.size() == st.tracks.size());
            for (size_t i = 0; i < got.size(); ++i) {
                const auto& g = got[i];
                const auto& r = st.tracks[i];
                REQUIRE(g.id == r.id);
                REQUIRE(g.hits == r.hits);
                REQUIRE(g.age == r.age);
                REQUIRE(g.confirmed);
                REQUIRE((g.x - r.x).cwiseAbs().maxCoeff() <= 1e-9);
                const double pmax = r.P.cwiseAbs().maxCoeff();
                REQUIRE((g.P - r.P).cwiseAbs().maxCoeff() <= 1e-9 * pmax);
                if (std::isnan(r.nis)) {
                    REQUIRE(std::isnan(g.nis));
                } else {
                    REQUIRE(std::abs(g.nis - r.nis) <= 1e-6);
                }
            }
        }
    }
}

TEST_CASE("tracker zaman artmali", "[tracker]") {
    const std::array<double, 8> p{0.0, 0.0, 0.0, 1000.0, 640.0, 360.0, 0.0, 0.0};
    const gokgoz::Camera cam(p);
    gokgoz::Tracker tracker(cam);
    tracker.step(1.0, {});
    REQUIRE_THROWS_AS(tracker.step(1.0, {}), std::invalid_argument);
    REQUIRE_THROWS_AS(tracker.step(0.5, {}), std::invalid_argument);
    REQUIRE_NOTHROW(tracker.step(1.1, {}));
}

TEST_CASE("tracker max_coast sonrasi dusurme", "[tracker]") {
    const std::array<double, 8> p{0.0, 0.0, 0.0, 1000.0, 640.0, 360.0, 0.0, 0.0};
    const gokgoz::Camera cam(p);
    gokgoz::TrackerConfig cfg;
    cfg.max_coast_s = 0.5;
    gokgoz::Tracker tracker(cam, cfg);
    const std::vector<Eigen::Vector2d> det{Eigen::Vector2d(640.0, 360.0)};
    REQUIRE(tracker.step(0.0, det).empty());
    REQUIRE(tracker.step(0.1, det).empty());
    const auto confirmed = tracker.step(0.2, det);
    REQUIRE(confirmed.size() == 1);
    REQUIRE(confirmed[0].hits == 3);
    // Kayip surdurulen iz hala doner.
    REQUIRE(tracker.step(0.3, {}).size() == 1);
    // 0.8 - 0.2 = 0.6 > max_coast_s, iz dusurulur.
    REQUIRE(tracker.step(0.8, {}).empty());
}
