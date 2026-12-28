#include "gokgoz/tracker.hpp"

#include <cmath>
#include <optional>
#include <stdexcept>

#include "gokgoz/assignment.hpp"

namespace gokgoz {

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr double kTwoPi = 2.0 * kPi;
constexpr double kGateCost = 1e6;

double wrap_az(double az) {
    double a = std::fmod(az, kTwoPi);
    if (a < 0.0) a += kTwoPi;
    return a;
}

}  // namespace

Tracker::Tracker(const Camera& camera, const TrackerConfig& config)
    : camera_(camera), config_(config) {}

std::vector<Track> Tracker::step(double t, const std::vector<Eigen::Vector2d>& detections) {
    if (!std::isnan(t_) && t <= t_) {
        throw std::invalid_argument("t must be strictly increasing");
    }
    const double dt = std::isnan(t_) ? 0.0 : t - t_;
    t_ = t;

    for (auto& trk : tracks_) {
        // Tahmin: F ve surec gurultusu Q.
        if (dt > 0.0) {
            Eigen::Matrix4d F = Eigen::Matrix4d::Identity();
            F(0, 2) = dt;
            F(1, 3) = dt;
            Eigen::Matrix2d q1;
            q1 << config_.q_acc * dt * dt * dt / 3.0, config_.q_acc * dt * dt / 2.0,
                  config_.q_acc * dt * dt / 2.0, config_.q_acc * dt;
            const double ce = std::cos(trk.x[1]);
            Eigen::Matrix4d Q = Eigen::Matrix4d::Zero();
            Q(0, 0) = q1(0, 0) / (ce * ce);
            Q(0, 2) = q1(0, 1) / (ce * ce);
            Q(2, 0) = q1(1, 0) / (ce * ce);
            Q(2, 2) = q1(1, 1) / (ce * ce);
            Q(1, 1) = q1(0, 0);
            Q(1, 3) = q1(0, 1);
            Q(3, 1) = q1(1, 0);
            Q(3, 3) = q1(1, 1);
            trk.x = F * trk.x;
            trk.x[0] = wrap_az(trk.x[0]);
            trk.P = F * trk.P * F.transpose() + Q;
        }
        trk.age += 1;
    }

    std::vector<Track*> confirmed;
    std::vector<Track*> tentative;
    for (auto& trk : tracks_) {
        if (trk.confirmed) {
            confirmed.push_back(&trk);
        } else {
            tentative.push_back(&trk);
        }
    }

    const int n_det = static_cast<int>(detections.size());
    std::vector<char> used(static_cast<std::size_t>(n_det), 0);
    const Eigen::Matrix2d R = config_.sigma_px * config_.sigma_px * Eigen::Matrix2d::Identity();

    for (const auto& group : {&confirmed, &tentative}) {
        std::vector<int> idx;
        for (int j = 0; j < n_det; ++j) {
            if (used[static_cast<std::size_t>(j)] == 0) idx.push_back(j);
        }
        if (group->empty() || idx.empty()) continue;

        const int n_trk = static_cast<int>(group->size());
        const int n_col = static_cast<int>(idx.size());
        Eigen::MatrixXd cost = Eigen::MatrixXd::Constant(n_trk, n_col, kGateCost);
        for (int i = 0; i < n_trk; ++i) {
            const Track& trk = *(*group)[static_cast<std::size_t>(i)];
            const auto m = camera_.measure(trk.x[0], trk.x[1]);
            if (!m.has_value()) continue;
            const Eigen::Matrix2d S = m->h * trk.P.topLeftCorner<2, 2>() * m->h.transpose() + R;
            const Eigen::Matrix2d Sinv = S.inverse();
            for (int j = 0; j < n_col; ++j) {
                const Eigen::Vector2d y =
                    detections[static_cast<std::size_t>(idx[static_cast<std::size_t>(j)])] - m->z;
                const double d2 = y.dot(Sinv * y);
                if (std::isfinite(d2) && d2 <= config_.gate) cost(i, j) = d2;
            }
        }
        const std::vector<int> assign = solve_assignment(cost);
        for (int r = 0; r < n_trk; ++r) {
            const int c = assign[static_cast<std::size_t>(r)];
            if (c < 0 || !(cost(r, c) < kGateCost)) continue;
            Track& trk = *(*group)[static_cast<std::size_t>(r)];
            const Eigen::Vector2d z =
                detections[static_cast<std::size_t>(idx[static_cast<std::size_t>(c)])];
            const auto m = camera_.measure(trk.x[0], trk.x[1]);
            if (!m.has_value()) continue;
            const Eigen::Vector2d y = z - m->z;
            const Eigen::Matrix2d S = m->h * trk.P.topLeftCorner<2, 2>() * m->h.transpose() + R;
            const Eigen::Matrix2d Sinv = S.inverse();
            const Eigen::Matrix<double, 4, 2> K =
                trk.P.topLeftCorner<4, 2>() * m->h.transpose() * Sinv;
            trk.x = trk.x + K * y;
            trk.x[0] = wrap_az(trk.x[0]);
            Eigen::Matrix<double, 2, 4> H = Eigen::Matrix<double, 2, 4>::Zero();
            H.leftCols<2>() = m->h;
            const Eigen::Matrix4d A = Eigen::Matrix4d::Identity() - K * H;
            trk.P = A * trk.P * A.transpose() + K * R * K.transpose();
            trk.nis = y.dot(Sinv * y);
            trk.hits += 1;
            trk.last_t = t;
            used[static_cast<std::size_t>(idx[static_cast<std::size_t>(c)])] = 1;
        }
    }

    std::vector<Track> kept;
    kept.reserve(tracks_.size());
    for (auto& trk : tracks_) {
        if (!trk.confirmed) {
            if (trk.hits >= config_.confirm_hits) {
                trk.confirmed = true;
            } else if (trk.hits + (config_.confirm_window - trk.age) < config_.confirm_hits) {
                continue;
            }
        } else if (t - trk.last_t > config_.max_coast_s) {
            continue;
        }
        kept.push_back(trk);
    }
    tracks_ = std::move(kept);

    for (int j = 0; j < n_det; ++j) {
        if (used[static_cast<std::size_t>(j)] != 0) continue;
        const Eigen::Vector2d& z = detections[static_cast<std::size_t>(j)];
        const Eigen::Vector3d d = camera_.unproject(z);
        const Eigen::Vector2d ae = unit_to_azel(d);
        const double az = wrap_az(ae.x());
        const double el = ae.y();
        const auto m = camera_.measure(az, el);
        if (!m.has_value()) continue;
        const Eigen::Matrix2d H2_inv = m->h.inverse();
        Track trk;
        trk.id = next_id_;
        trk.x = Eigen::Vector4d(az, el, 0.0, 0.0);
        trk.P = Eigen::Matrix4d::Zero();
        trk.P.topLeftCorner<2, 2>() =
            config_.sigma_px * config_.sigma_px * H2_inv * H2_inv.transpose();
        trk.P(2, 2) = config_.init_rate_sigma * config_.init_rate_sigma;
        trk.P(3, 3) = config_.init_rate_sigma * config_.init_rate_sigma;
        trk.hits = 1;
        trk.age = 1;
        trk.last_t = t;
        trk.confirmed = false;
        trk.nis = std::numeric_limits<double>::quiet_NaN();
        tracks_.push_back(trk);
        next_id_ += 1;
    }

    std::vector<Track> out;
    for (const auto& trk : tracks_) {
        if (trk.confirmed) out.push_back(trk);
    }
    return out;
}

}  // namespace gokgoz
