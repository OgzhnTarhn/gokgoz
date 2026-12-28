#pragma once

#include <filesystem>
#include <memory>
#include <opencv2/core.hpp>
#include <vector>

namespace gokgoz {

/// Piksel merkezi kurali: sol ust pikselin merkezi (0.5, 0.5).
struct Detection {
    double x;
    double y;
    double score;
};

/// Ag cikisini (3 kanal: isi logit, dx, dy; adim 4) noktalara cevirir.
/// 3x3 yerel en buyukler, puana gore azalan, en cok k tane.
std::vector<Detection> decode(const float* out, int rows, int cols, int k = 50,
                              double min_score = 0.01);

/// Goruntuyu 0-1'e olcekler, 31x31 yerel ortalamayi cikarir, 8 ile carpar (CV_32FC1).
/// Kenarda yalniz goruntu ici pikseller ortalanir. Python karsiligi: PointNet.contrast.
cv::Mat local_contrast(const cv::Mat& gray);

class Detector {
public:
    Detector(const std::filesystem::path& model, int threads = 4);
    ~Detector();
    Detector(Detector&&) noexcept;
    Detector& operator=(Detector&&) noexcept;

    /// gray: CV_8UC1. Boyut 4'un kati degilse sag ve alttan kirpilir.
    std::vector<Detection> detect(const cv::Mat& gray, int k = 50, double min_score = 0.01);

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

}  // namespace gokgoz
