#pragma once

#include <Eigen/Dense>
#include <limits>
#include <vector>

#include "gokgoz/camera.hpp"

namespace gokgoz {

struct TrackerConfig {
    double q_acc = 2e-8;            ///< rad^2/s^3
    double sigma_px = 1.0;
    double gate = 13.8;             ///< Mahalanobis karesi
    int confirm_hits = 3;
    int confirm_window = 5;
    double max_coast_s = 3.0;
    double init_rate_sigma = 0.02;  ///< rad/s
    double init_max_rate = 0.05;    ///< rad/s
};

/// Durum: az, el, az hizi, el hizi (rad, rad/s).
struct Track {
    int id = 0;
    Eigen::Vector4d x = Eigen::Vector4d::Zero();
    Eigen::Matrix4d P = Eigen::Matrix4d::Identity();
    int hits = 0;
    int age = 0;                    ///< olusumdan beri gecen kare sayisi
    double last_t = 0.0;            ///< son eslesme zamani
    bool confirmed = false;
    double nis = std::numeric_limits<double>::quiet_NaN();
};

class Tracker {
public:
    Tracker(const Camera& camera, const TrackerConfig& config = {});

    /// Kareyi isler, onayli izleri (kayip surdurulenler dahil) dondurur.
    /// t artmiyorsa std::invalid_argument firlatir.
    std::vector<Track> step(double t, const std::vector<Eigen::Vector2d>& detections);

private:
    Camera camera_;
    TrackerConfig config_;
    std::vector<Track> tracks_;
    int next_id_ = 1;
    double t_ = std::numeric_limits<double>::quiet_NaN();
};

}  // namespace gokgoz
