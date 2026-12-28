#include "gokgoz/detector.hpp"

#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wshadow"
#include <onnxruntime_cxx_api.h>
#pragma GCC diagnostic pop

#include <opencv2/imgproc.hpp>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <utility>

namespace gokgoz {

std::vector<Detection> decode(const float* out, int rows, int cols, int k,
                              double min_score) {
    std::vector<Detection> dets;
    if (out == nullptr || rows <= 0 || cols <= 0 || k <= 0) {
        return dets;
    }
    const std::size_t plane =
        static_cast<std::size_t>(rows) * static_cast<std::size_t>(cols);
    const float* heat = out;
    const float* dxs = out + plane;
    const float* dys = out + 2 * plane;
    const std::size_t ucols = static_cast<std::size_t>(cols);

    for (int r = 0; r < rows; ++r) {
        for (int c = 0; c < cols; ++c) {
            const std::size_t idx =
                static_cast<std::size_t>(r) * ucols + static_cast<std::size_t>(c);
            const float logit = heat[idx];
            const float score = 1.0f / (1.0f + std::exp(-logit));
            // Esik altindaki hucrelerde komsulara bakmadan gec.
            if (static_cast<double>(score) < min_score) {
                continue;
            }
            bool peak = true;
            for (int dr = -1; dr <= 1 && peak; ++dr) {
                const int rr = r + dr;
                if (rr < 0 || rr >= rows) {
                    continue;
                }
                for (int dc = -1; dc <= 1; ++dc) {
                    const int cc = c + dc;
                    if (cc < 0 || cc >= cols || (dr == 0 && dc == 0)) {
                        continue;
                    }
                    const float nb =
                        heat[static_cast<std::size_t>(rr) * ucols +
                             static_cast<std::size_t>(cc)];
                    if (nb > logit) {
                        peak = false;
                        break;
                    }
                }
            }
            if (!peak) {
                continue;
            }
            Detection d;
            d.x = (static_cast<double>(c) + 0.5 + static_cast<double>(dxs[idx])) * 4.0;
            d.y = (static_cast<double>(r) + 0.5 + static_cast<double>(dys[idx])) * 4.0;
            d.score = static_cast<double>(score);
            dets.push_back(d);
        }
    }

    std::stable_sort(dets.begin(), dets.end(),
                     [](const Detection& a, const Detection& b) {
                         return a.score > b.score;
                     });
    if (static_cast<int>(dets.size()) > k) {
        dets.resize(static_cast<std::size_t>(k));
    }
    return dets;
}

cv::Mat local_contrast(const cv::Mat& gray) {
    constexpr int R = 15;
    cv::Mat sum;
    cv::boxFilter(gray, sum, CV_32S, cv::Size(2 * R + 1, 2 * R + 1), cv::Point(-1, -1), false,
                  cv::BORDER_CONSTANT | cv::BORDER_ISOLATED);
    const int h = gray.rows;
    const int w = gray.cols;
    const auto span = [](int i, int n) { return std::min(i + R, n - 1) - std::max(i - R, 0) + 1; };
    cv::Mat out(h, w, CV_32FC1);
    for (int r = 0; r < h; ++r) {
        const uchar* src = gray.ptr<uchar>(r);
        const int* total = sum.ptr<int>(r);
        float* dst = out.ptr<float>(r);
        const int ny = span(r, h);
        for (int c = 0; c < w; ++c) {
            const float mean = static_cast<float>(total[c]) / static_cast<float>(ny * span(c, w));
            dst[c] = (static_cast<float>(src[c]) - mean) * (8.0f / 255.0f);
        }
    }
    return out;
}

namespace {

Ort::SessionOptions make_options(int threads) {
    Ort::SessionOptions opts;
    opts.SetIntraOpNumThreads(threads);
    opts.SetInterOpNumThreads(1);
    opts.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_ALL);
    return opts;
}

}  // namespace

struct Detector::Impl {
    Ort::Env env;
    Ort::Session session;
    Ort::MemoryInfo memory_info;
    cv::Mat input;

    Impl(const std::filesystem::path& model, int threads)
        : env(ORT_LOGGING_LEVEL_WARNING, "gokgoz"),
          session(env, model.string().c_str(), make_options(threads)),
          memory_info(Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault)) {}
};

Detector::Detector(const std::filesystem::path& model, int threads) {
    if (!std::filesystem::exists(model)) {
        throw std::runtime_error("model dosyasi bulunamadi: " + model.string());
    }
    try {
        impl_ = std::make_unique<Impl>(model, threads);
    } catch (const Ort::Exception& e) {
        throw std::runtime_error("model yuklenemedi: " + model.string() + ": " +
                                 e.what());
    }
}

Detector::~Detector() = default;
Detector::Detector(Detector&&) noexcept = default;
Detector& Detector::operator=(Detector&&) noexcept = default;

std::vector<Detection> Detector::detect(const cv::Mat& gray, int k,
                                        double min_score) {
    if (gray.empty() || gray.type() != CV_8UC1) {
        throw std::invalid_argument("gray bos olmayan CV_8UC1 olmali");
    }
    const int h = gray.rows - gray.rows % 4;
    const int w = gray.cols - gray.cols % 4;
    if (h < 32 || w < 32) {
        throw std::invalid_argument("goruntu en az 32x32 olmali");
    }

    Impl& im = *impl_;
    im.input = local_contrast(gray(cv::Rect(0, 0, w, h)));

    const std::array<int64_t, 4> in_shape{1, 1, h, w};
    Ort::Value in_tensor = Ort::Value::CreateTensor<float>(
        im.memory_info, im.input.ptr<float>(), im.input.total(), in_shape.data(),
        in_shape.size());
    const char* in_names[] = {"contrast"};
    const char* out_names[] = {"out"};
    std::vector<Ort::Value> outputs = im.session.Run(
        Ort::RunOptions{nullptr}, in_names, &in_tensor, 1, out_names, 1);

    const auto shape = outputs[0].GetTensorTypeAndShapeInfo().GetShape();
    const int rows = static_cast<int>(shape[2]);
    const int cols = static_cast<int>(shape[3]);
    const float* data = outputs[0].GetTensorData<float>();
    return decode(data, rows, cols, k, min_score);
}

}  // namespace gokgoz
