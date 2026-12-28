#include "gokgoz/camera.hpp"

#include <algorithm>
#include <cmath>

namespace gokgoz {

namespace {

constexpr double kPi = 3.14159265358979323846;

double undistort_radius(double rd, double k1, double k2) {
    double r = rd;
    for (int i = 0; i < 50; ++i) {
        const double r2 = r * r;
        const double slope = std::max(1.0 + 3.0 * k1 * r2 + 5.0 * k2 * r2 * r2, 1e-3);
        const double step = (r * (1.0 + k1 * r2 + k2 * r2 * r2) - rd) / slope;
        r -= step;
        if (!(std::abs(step) > 1e-14)) break;
    }
    return r;
}

}  // namespace

Camera::Camera(const std::array<double, 8>& p)
    : f_(p[3]), cx_(p[4]), cy_(p[5]), k1_(p[6]), k2_(p[7]) {
    const double yaw = p[0], pitch = p[1], roll = p[2];
    const double sy = std::sin(yaw), cy = std::cos(yaw);
    const double sp = std::sin(pitch), cp = std::cos(pitch);
    const double sr = std::sin(roll), cr = std::cos(roll);
    const Eigen::Vector3d right(cy, -sy, 0.0);
    const Eigen::Vector3d down(sy * sp, cy * sp, -cp);
    const Eigen::Vector3d forward(sy * cp, cy * cp, sp);
    // Kamera saat yonunde donunce kendi sag ekseni asagiya dogru doner.
    rot_.row(0) = cr * right + sr * down;
    rot_.row(1) = -sr * right + cr * down;
    rot_.row(2) = forward;
}

std::optional<Eigen::Vector2d> Camera::project(const Eigen::Vector3d& d_enu) const {
    const Eigen::Vector3d c = rot_ * d_enu;
    if (!(c.z() > 1e-6)) return std::nullopt;
    const double x = c.x() / c.z();
    const double y = c.y() / c.z();
    const double r2 = x * x + y * y;
    if (!(1.0 + 3.0 * k1_ * r2 + 5.0 * k2_ * r2 * r2 > 0.0)) return std::nullopt;
    const double s = 1.0 + k1_ * r2 + k2_ * r2 * r2;
    return Eigen::Vector2d(f_ * s * x + cx_, f_ * s * y + cy_);
}

Eigen::Vector3d Camera::unproject(const Eigen::Vector2d& px) const {
    Eigen::Vector2d q((px.x() - cx_) / f_, (px.y() - cy_) / f_);
    const double rd = std::hypot(q.x(), q.y());
    const double r = undistort_radius(rd, k1_, k2_);
    if (rd > 0.0) q *= r / rd;
    Eigen::Vector3d c(q.x(), q.y(), 1.0);
    c.normalize();
    return rot_.transpose() * c;
}

std::optional<Camera::Measurement> Camera::measure(double az, double el) const {
    const Eigen::Vector3d c = rot_ * azel_to_unit(az, el);
    if (c.z() <= 1e-6) return std::nullopt;
    const double x = c.x() / c.z();
    const double y = c.y() / c.z();
    const double r2 = x * x + y * y;
    const double s = 1.0 + k1_ * r2 + k2_ * r2 * r2;
    const Eigen::Vector2d z(f_ * s * x + cx_, f_ * s * y + cy_);
    const double ds = k1_ + 2.0 * k2_ * r2;
    Eigen::Matrix2d j_px;
    j_px << s + 2.0 * x * x * ds, 2.0 * x * y * ds,
            2.0 * x * y * ds, s + 2.0 * y * y * ds;
    j_px *= f_;
    Eigen::Matrix<double, 2, 3> j_proj;
    j_proj << 1.0, 0.0, -x,
              0.0, 1.0, -y;
    j_proj /= c.z();
    const double ca = std::cos(az), sa = std::sin(az);
    const double ce = std::cos(el), se = std::sin(el);
    Eigen::Matrix<double, 3, 2> j_ang;
    j_ang << ce * ca, -se * sa,
             -ce * sa, -se * ca,
             0.0, ce;
    Measurement m;
    m.z = z;
    m.h.setZero();
    m.h = j_px * j_proj * rot_ * j_ang;
    return m;
}

Eigen::Vector3d azel_to_unit(double az, double el) {
    const double ce = std::cos(el);
    return Eigen::Vector3d(ce * std::sin(az), ce * std::cos(az), std::sin(el));
}

Eigen::Vector2d unit_to_azel(const Eigen::Vector3d& d) {
    double az = std::atan2(d.x(), d.y());
    if (az < 0.0) az += 2.0 * kPi;
    const double n = d.norm();
    const double z = n > 0.0 ? std::clamp(d.z() / n, -1.0, 1.0) : 0.0;
    return Eigen::Vector2d(az, std::asin(z));
}

}  // namespace gokgoz
