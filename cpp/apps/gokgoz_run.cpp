#include <algorithm>
#include <array>
#include <charconv>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include <Eigen/Dense>
#include <nlohmann/json.hpp>
#include <opencv2/core.hpp>
#include <opencv2/core/utils/logger.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>
#include <opencv2/videoio.hpp>

#include "gokgoz/camera.hpp"
#include "gokgoz/detector.hpp"
#include "gokgoz/tracker.hpp"

namespace {

using json = nlohmann::ordered_json;

constexpr const char* kUsage =
    "Usage: gokgoz_run --model M.onnx --calib C.json (--images DIR | --video PATH) --out OUT.jsonl\n"
    "                  [--fps 10] [--threads 4] [--min-score 0.3] [--raw-score 0.01] [--repeat 1]\n";

[[noreturn]] void fail(const std::string& message) {
    throw std::runtime_error(message);
}

std::string one_line(std::string text) {
    for (char& c : text) {
        if (c == '\n' || c == '\r') {
            c = ' ';
        }
    }
    return text;
}

double parse_double(const std::string& option, const std::string& text) {
    double value = 0.0;
    const char* begin = text.data();
    const char* end = begin + text.size();
    const auto result = std::from_chars(begin, end, value);
    if (result.ec != std::errc() || result.ptr != end || !std::isfinite(value)) {
        fail("invalid value for " + option + ": " + text);
    }
    return value;
}

int parse_int(const std::string& option, const std::string& text) {
    int value = 0;
    const char* begin = text.data();
    const char* end = begin + text.size();
    const auto result = std::from_chars(begin, end, value);
    if (result.ec != std::errc() || result.ptr != end) {
        fail("invalid value for " + option + ": " + text);
    }
    return value;
}

struct Options {
    std::string model;
    std::string calib;
    std::string images;
    std::string video;
    std::string out;
    double fps = 10.0;
    int threads = 4;
    double min_score = 0.3;
    double raw_score = 0.01;
    int repeat = 1;
    bool has_images = false;
    bool has_video = false;
};

struct ParseResult {
    Options options;
    bool help = false;
};

ParseResult parse_args(int argc, char** argv) {
    ParseResult result;
    Options& opt = result.options;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--help" || arg == "-h") {
            result.help = true;
            return result;
        }
        if (arg.empty() || arg[0] != '-') {
            fail("unexpected argument: " + arg);
        }
        std::string name = arg;
        std::string inline_value;
        bool has_inline = false;
        const auto eq = arg.find('=');
        if (eq != std::string::npos) {
            name = arg.substr(0, eq);
            inline_value = arg.substr(eq + 1);
            has_inline = true;
        }
        const auto take = [&]() -> std::string {
            if (has_inline) {
                return inline_value;
            }
            if (i + 1 >= argc) {
                fail("missing value for " + name);
            }
            return argv[++i];
        };
        if (name == "--model") {
            opt.model = take();
        } else if (name == "--calib") {
            opt.calib = take();
        } else if (name == "--images") {
            opt.images = take();
            opt.has_images = true;
        } else if (name == "--video") {
            opt.video = take();
            opt.has_video = true;
        } else if (name == "--out") {
            opt.out = take();
        } else if (name == "--fps") {
            opt.fps = parse_double(name, take());
        } else if (name == "--threads") {
            opt.threads = parse_int(name, take());
        } else if (name == "--min-score") {
            opt.min_score = parse_double(name, take());
        } else if (name == "--raw-score") {
            opt.raw_score = parse_double(name, take());
        } else if (name == "--repeat") {
            opt.repeat = parse_int(name, take());
        } else {
            fail("unknown option: " + name);
        }
    }
    if (opt.model.empty()) {
        fail("missing required option: --model");
    }
    if (opt.calib.empty()) {
        fail("missing required option: --calib");
    }
    if (opt.out.empty()) {
        fail("missing required option: --out");
    }
    if (opt.has_images && opt.has_video) {
        fail("--images and --video cannot be used together");
    }
    if (!opt.has_images && !opt.has_video) {
        fail("one of --images or --video is required");
    }
    if (!(opt.fps > 0.0)) {
        fail("--fps must be positive");
    }
    if (opt.threads < 1) {
        fail("--threads must be at least 1");
    }
    if (opt.repeat < 1) {
        fail("--repeat must be at least 1");
    }
    return result;
}

std::array<double, 8> load_calib(const std::string& path) {
    std::ifstream in(path);
    if (!in) {
        fail("cannot read calib: " + path);
    }
    json doc;
    try {
        in >> doc;
    } catch (const std::exception& e) {
        fail("invalid calib JSON: " + path + ": " + e.what());
    }
    if (!doc.is_object() || !doc.contains("p") || !doc["p"].is_array()) {
        fail("calib must contain an array \"p\": " + path);
    }
    const json& arr = doc["p"];
    if (arr.size() != 8) {
        fail("calib \"p\" must have 8 numbers: " + path);
    }
    std::array<double, 8> p{};
    for (std::size_t i = 0; i < p.size(); ++i) {
        if (!arr[i].is_number()) {
            fail("calib \"p\" must contain numbers: " + path);
        }
        p[i] = arr[i].get<double>();
        if (!std::isfinite(p[i])) {
            fail("calib \"p\" must be finite: " + path);
        }
    }
    return p;
}

double percentile(const std::vector<double>& sorted, double p) {
    if (sorted.empty()) {
        return 0.0;
    }
    const std::size_t n = sorted.size();
    const double rank = std::ceil(p / 100.0 * static_cast<double>(n));
    std::size_t index = rank < 1.0 ? 0 : static_cast<std::size_t>(rank) - 1;
    if (index >= n) {
        index = n - 1;
    }
    return sorted[index];
}

struct Runner {
    const Options& opt;
    gokgoz::Detector& detector;
    gokgoz::Tracker& tracker;
    std::ofstream& out;
    std::vector<double> timings;
    int frames = 0;
    bool warmed = false;

    void process(const cv::Mat& gray, const std::string& name) {
        const int index = frames;
        const double t = static_cast<double>(index + 1) / opt.fps;

        if (!warmed) {
            detector.detect(gray, 50, opt.raw_score);
            warmed = true;
        }

        std::vector<gokgoz::Detection> detections;
        const std::size_t first = timings.size();
        for (int r = 0; r < opt.repeat; ++r) {
            const auto start = std::chrono::steady_clock::now();
            detections = detector.detect(gray, 50, opt.raw_score);
            const auto stop = std::chrono::steady_clock::now();
            timings.push_back(std::chrono::duration<double, std::milli>(stop - start).count());
        }

        std::vector<Eigen::Vector2d> points;
        points.reserve(detections.size());
        for (const auto& d : detections) {
            if (d.score >= opt.min_score) {
                points.emplace_back(d.x, d.y);
            }
        }

        const auto step_start = std::chrono::steady_clock::now();
        const std::vector<gokgoz::Track> tracks = tracker.step(t, points);
        const auto step_stop = std::chrono::steady_clock::now();
        timings[first] +=
            std::chrono::duration<double, std::milli>(step_stop - step_start).count();

        json line;
        line["frame"] = index;
        line["name"] = name;
        line["t"] = t;
        line["ms"] = timings[first];
        json det_json = json::array();
        for (const auto& d : detections) {
            det_json.push_back(json::array({d.x, d.y, d.score}));
        }
        line["detections"] = std::move(det_json);
        json tracks_json = json::array();
        for (const auto& trk : tracks) {
            json item;
            item["id"] = trk.id;
            item["az"] = trk.x[0];
            item["el"] = trk.x[1];
            item["vaz"] = trk.x[2];
            item["vel"] = trk.x[3];
            json p = json::array();
            for (int row = 0; row < 4; ++row) {
                for (int col = 0; col < 4; ++col) {
                    p.push_back(trk.P(row, col));
                }
            }
            item["P"] = std::move(p);
            item["hits"] = trk.hits;
            item["age"] = trk.age;
            item["last_t"] = trk.last_t;
            tracks_json.push_back(std::move(item));
        }
        line["tracks"] = std::move(tracks_json);
        out << line.dump() << '\n';
        if (!out) {
            fail("cannot write output: " + opt.out);
        }
        ++frames;
    }
};

int run(int argc, char** argv) {
    cv::utils::logging::setLogLevel(cv::utils::logging::LOG_LEVEL_SILENT);

    const ParseResult parsed = parse_args(argc, argv);
    if (parsed.help) {
        std::cout << kUsage;
        return 0;
    }
    const Options& opt = parsed.options;

    const std::array<double, 8> p = load_calib(opt.calib);
    const gokgoz::Camera camera(p);
    gokgoz::Detector detector(opt.model, opt.threads);
    gokgoz::Tracker tracker(camera);

    std::vector<std::filesystem::path> files;
    cv::VideoCapture capture;
    cv::Mat first_frame;
    if (opt.has_images) {
        const std::filesystem::path dir(opt.images);
        std::error_code ec;
        if (!std::filesystem::is_directory(dir, ec)) {
            fail("images directory not found: " + opt.images);
        }
        for (const auto& entry : std::filesystem::directory_iterator(dir)) {
            if (!entry.is_regular_file()) {
                continue;
            }
            if (entry.path().extension() == ".png") {
                files.push_back(entry.path());
            }
        }
        std::sort(files.begin(), files.end(),
                  [](const std::filesystem::path& a, const std::filesystem::path& b) {
                      return a.filename().string() < b.filename().string();
                  });
        if (files.empty()) {
            fail("no frames: no *.png files in " + opt.images);
        }
    } else {
        if (!capture.open(opt.video)) {
            fail("cannot open video: " + opt.video);
        }
        if (!capture.read(first_frame) || first_frame.empty()) {
            fail("no frames: " + opt.video);
        }
    }

    std::ofstream out(opt.out, std::ios::binary | std::ios::trunc);
    if (!out) {
        fail("cannot open output: " + opt.out);
    }

    Runner runner{opt, detector, tracker, out};

    if (opt.has_images) {
        for (const auto& path : files) {
            const cv::Mat gray = cv::imread(path.string(), cv::IMREAD_GRAYSCALE);
            if (gray.empty()) {
                fail("cannot read image: " + path.string());
            }
            runner.process(gray, path.filename().string());
        }
    } else {
        const auto handle = [&](const cv::Mat& frame) {
            cv::Mat gray;
            if (frame.channels() == 1) {
                gray = frame;
            } else {
                cv::cvtColor(frame, gray, cv::COLOR_BGR2GRAY);
            }
            runner.process(gray, "");
        };
        handle(first_frame);
        cv::Mat frame;
        while (capture.read(frame)) {
            if (frame.empty()) {
                break;
            }
            handle(frame);
        }
    }

    out.flush();
    if (!out) {
        fail("cannot write output: " + opt.out);
    }
    out.close();

    std::vector<double> sorted = runner.timings;
    std::sort(sorted.begin(), sorted.end());

    json summary;
    summary["frames"] = runner.frames;
    summary["timings"] = runner.timings.size();
    summary["threads"] = opt.threads;
    summary["p50_ms"] = percentile(sorted, 50.0);
    summary["p95_ms"] = percentile(sorted, 95.0);
    summary["max_ms"] = sorted.empty() ? 0.0 : sorted.back();
    std::cout << summary.dump() << '\n';
    return 0;
}

}  // namespace

int main(int argc, char** argv) {
    try {
        return run(argc, argv);
    } catch (const std::exception& e) {
        std::cerr << "gokgoz_run: " << one_line(e.what()) << '\n';
        return 2;
    } catch (...) {
        std::cerr << "gokgoz_run: unknown error\n";
        return 2;
    }
}
