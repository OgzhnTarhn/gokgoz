#include <catch2/catch_test_macros.hpp>
#include <nlohmann/json.hpp>

#include <array>
#include <cmath>
#include <fstream>
#include <string>
#include <vector>

#include "gokgoz/camera.hpp"

namespace {

using json = nlohmann::json;

struct Case {
    std::array<double, 8> p{};
    Eigen::Matrix3d rot{};
    std::vector<Eigen::Vector2d> px;
    std::vector<Eigen::Vector3d> dir;
    std::vector<std::optional<Eigen::Vector2d>> proj;
    struct Meas {
        double az, el;
        std::optional<Eigen::Vector2d> z;
        std::optional<Eigen::Matrix2d> h;
    };
    std::vector<Meas> measure;
};

std::vector<Case> load_cases() {
    std::ifstream in(std::string(TEST_DATA_DIR) + "/camera.json");
    REQUIRE(in.good());
    json j;
    in >> j;
    std::vector<Case> out;
    for (const auto& c : j) {
        Case k;
        for (int i = 0; i < 8; ++i) k.p[static_cast<size_t>(i)] = c["p"][i].get<double>();
        for (int i = 0; i < 9; ++i)
            k.rot(i / 3, i % 3) = c["rot"][i].get<double>();
        for (const auto& v : c["px"])
            k.px.emplace_back(v[0].get<double>(), v[1].get<double>());
        for (const auto& v : c["dir"])
            k.dir.emplace_back(v[0].get<double>(), v[1].get<double>(), v[2].get<double>());
        for (const auto& v : c["proj"]) {
            if (v.is_null())
                k.proj.emplace_back(std::nullopt);
            else
                k.proj.emplace_back(Eigen::Vector2d(v[0].get<double>(), v[1].get<double>()));
        }
        for (const auto& m : c["measure"]) {
            Case::Meas mm;
            mm.az = m["az"].get<double>();
            mm.el = m["el"].get<double>();
            if (m["z"][0].is_null()) {
                mm.z = std::nullopt;
                mm.h = std::nullopt;
            } else {
                mm.z = Eigen::Vector2d(m["z"][0].get<double>(), m["z"][1].get<double>());
                Eigen::Matrix2d h;
                for (int i = 0; i < 4; ++i)
                    h(i / 2, i % 2) = m["h"][i].get<double>();
                mm.h = h;
            }
            k.measure.push_back(mm);
        }
        out.push_back(k);
    }
    return out;
}

}  // namespace

TEST_CASE("kamera veri dosyasi", "[camera]") {
    const auto cases = load_cases();
    REQUIRE(!cases.empty());
    for (const auto& c : cases) {
        const gokgoz::Camera cam(c.p);
        REQUIRE((cam.rotation() - c.rot).cwiseAbs().maxCoeff() < 1e-12);

        REQUIRE(c.dir.size() == c.px.size() + 2);
        for (size_t i = 0; i < c.px.size(); ++i) {
            const Eigen::Vector3d d = cam.unproject(c.px[i]);
            REQUIRE((d - c.dir[i]).cwiseAbs().maxCoeff() < 1e-10);
        }

        REQUIRE(c.proj.size() == c.dir.size());
        for (size_t i = 0; i < c.dir.size(); ++i) {
            const auto got = cam.project(c.dir[i]);
            if (!c.proj[i].has_value()) {
                REQUIRE(!got.has_value());
            } else {
                REQUIRE(got.has_value());
                REQUIRE((*got - *c.proj[i]).cwiseAbs().maxCoeff() < 1e-7);
            }
        }

        for (const auto& m : c.measure) {
            const auto got = cam.measure(m.az, m.el);
            if (!m.z.has_value()) {
                REQUIRE(!got.has_value());
            } else {
                REQUIRE(got.has_value());
                REQUIRE((got->z - *m.z).cwiseAbs().maxCoeff() < 1e-7);
                REQUIRE((got->h - *m.h).cwiseAbs().maxCoeff() < 1e-5);
            }
        }
    }
}

TEST_CASE("azel gidis donus", "[camera]") {
    for (double az : {0.0, 0.3, 1.5, 3.0, 5.5, 6.2}) {
        for (double el : {-1.2, -0.4, 0.0, 0.5, 1.3}) {
            const Eigen::Vector3d d = gokgoz::azel_to_unit(az, el);
            const Eigen::Vector2d ae = gokgoz::unit_to_azel(d);
            REQUIRE(std::abs(ae.x() - az) < 1e-12);
            REQUIRE(std::abs(ae.y() - el) < 1e-12);
        }
    }
    const Eigen::Vector2d ae = gokgoz::unit_to_azel(Eigen::Vector3d(0.0, -1.0, 0.0));
    REQUIRE(ae.x() >= 0.0);
    REQUIRE(ae.x() < 2.0 * 3.14159265358979323846);
}

TEST_CASE("guclu negatif k1 tekduze olmayan bozulma", "[camera]") {
    const std::array<double, 8> p{0.0, 0.0, 0.0, 1000.0, 640.0, 360.0, -0.5, 0.0};
    const gokgoz::Camera cam(p);
    // Genis yon: r2 ~ 1.0, 1 + 3*k1*r2 = -0.5 < 0.
    const Eigen::Vector3d wide = Eigen::Vector3d(1.0, 1.0, 1.0).normalized();
    REQUIRE(!cam.project(wide).has_value());
    const Eigen::Vector3d center(0.0, 1.0, 0.0);
    REQUIRE(cam.project(center).has_value());
}
