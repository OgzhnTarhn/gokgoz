#pragma once

#include <Eigen/Dense>
#include <array>
#include <optional>

namespace gokgoz {

/// Sabit kamera. Parametre sirasi Python ile ayni: yaw, pitch, roll, f, cx, cy, k1, k2.
/// Dunya eksenleri ENU, kamera eksenleri x sag, y asagi, z ileri.
class Camera {
public:
    explicit Camera(const std::array<double, 8>& p);

    /// ENU yonunu piksele dusurur; kamera arkasi ya da tekduze olmayan bozulma icin bos doner.
    [[nodiscard]] std::optional<Eigen::Vector2d> project(const Eigen::Vector3d& d_enu) const;

    /// Pikselin ENU birim yonu (Newton ile bozulma tersi).
    [[nodiscard]] Eigen::Vector3d unproject(const Eigen::Vector2d& px) const;

    struct Measurement {
        Eigen::Vector2d z;
        Eigen::Matrix2d h;  ///< d(u,v)/d(az,el), analitik
    };

    /// (az, el) yonunun pikseli ve analitik turevi; yalniz kamera arkasi (z <= 1e-6) icin bos.
    [[nodiscard]] std::optional<Measurement> measure(double az, double el) const;

    [[nodiscard]] const Eigen::Matrix3d& rotation() const { return rot_; }

private:
    Eigen::Matrix3d rot_;
    double f_, cx_, cy_, k1_, k2_;
};

/// az kuzeyden saat yonunde, el yukseklik (radyan).
Eigen::Vector3d azel_to_unit(double az, double el);
Eigen::Vector2d unit_to_azel(const Eigen::Vector3d& d);

}  // namespace gokgoz
