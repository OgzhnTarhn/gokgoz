#include "gokgoz/assignment.hpp"

#include <catch2/catch_test_macros.hpp>
#include <nlohmann/json.hpp>

#include <algorithm>
#include <cmath>
#include <fstream>
#include <limits>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

// rows <= cols icin tum enjeksiyonlari dener.
std::vector<int> brute_force(const std::vector<double>& flat, int rows, int cols) {
    std::vector<int> perm(static_cast<std::size_t>(cols));
    std::iota(perm.begin(), perm.end(), 0);
    std::vector<int> best(static_cast<std::size_t>(rows), -1);
    double best_total = std::numeric_limits<double>::infinity();
    do {
        double total = 0.0;
        for (int i = 0; i < rows; ++i) {
            total += flat[static_cast<std::size_t>(i * cols + perm[static_cast<std::size_t>(i)])];
        }
        if (total < best_total) {
            best_total = total;
            for (int i = 0; i < rows; ++i) {
                best[static_cast<std::size_t>(i)] = perm[static_cast<std::size_t>(i)];
            }
        }
    } while (std::next_permutation(perm.begin(), perm.end()));
    return best;
}

}  // namespace

TEST_CASE("assignment veri dosyasi", "[assignment]") {
    std::ifstream in(std::string(TEST_DATA_DIR) + "/assignment.json");
    REQUIRE(in.good());
    nlohmann::json data;
    in >> data;
    REQUIRE(data.is_array());
    for (const auto& item : data) {
        const int rows = item.at("rows").get<int>();
        const int cols = item.at("cols").get<int>();
        const auto flat = item.at("cost").get<std::vector<double>>();
        const double total = item.at("total").get<double>();
        REQUIRE(flat.size() == static_cast<std::size_t>(rows * cols));

        Eigen::MatrixXd cost(rows, cols);
        for (int i = 0; i < rows; ++i) {
            for (int j = 0; j < cols; ++j) {
                cost(i, j) = flat[static_cast<std::size_t>(i * cols + j)];
            }
        }
        const auto res = gokgoz::solve_assignment(cost);
        REQUIRE(res.size() == static_cast<std::size_t>(rows));

        std::vector<int> used(static_cast<std::size_t>(cols), 0);
        int assigned = 0;
        double sum = 0.0;
        for (int i = 0; i < rows; ++i) {
            const int c = res[static_cast<std::size_t>(i)];
            if (c < 0) {
                continue;
            }
            REQUIRE(c < cols);
            REQUIRE(used[static_cast<std::size_t>(c)] == 0);
            used[static_cast<std::size_t>(c)] = 1;
            ++assigned;
            sum += cost(i, c);
        }
        REQUIRE(assigned == std::min(rows, cols));
        REQUIRE(std::abs(sum - total) <= 1e-6);
    }
}

TEST_CASE("assignment kaba kuvvet karsilastirma", "[assignment]") {
    std::mt19937 rng(12345u);
    std::uniform_real_distribution<double> dist(0.0, 20.0);
    const int rows = 4;
    const int cols = 5;
    for (int t = 0; t < 200; ++t) {
        std::vector<double> flat(static_cast<std::size_t>(rows * cols));
        Eigen::MatrixXd cost(rows, cols);
        for (int i = 0; i < rows; ++i) {
            for (int j = 0; j < cols; ++j) {
                const double v = dist(rng);
                flat[static_cast<std::size_t>(i * cols + j)] = v;
                cost(i, j) = v;
            }
        }
        const auto res = gokgoz::solve_assignment(cost);
        const auto ref = brute_force(flat, rows, cols);
        REQUIRE(res.size() == static_cast<std::size_t>(rows));
        double sum_res = 0.0;
        double sum_ref = 0.0;
        for (int i = 0; i < rows; ++i) {
            const int c = res[static_cast<std::size_t>(i)];
            REQUIRE(c >= 0);
            REQUIRE(c < cols);
            sum_res += flat[static_cast<std::size_t>(i * cols + c)];
            sum_ref += flat[static_cast<std::size_t>(i * cols + ref[static_cast<std::size_t>(i)])];
        }
        REQUIRE(std::abs(sum_res - sum_ref) <= 1e-9);
    }
}

TEST_CASE("assignment sonlu olmayan maliyet", "[assignment]") {
    Eigen::MatrixXd cost(2, 2);
    cost << 1.0, 2.0, 3.0, std::numeric_limits<double>::quiet_NaN();
    REQUIRE_THROWS_AS(gokgoz::solve_assignment(cost), std::invalid_argument);
    cost(1, 1) = std::numeric_limits<double>::infinity();
    REQUIRE_THROWS_AS(gokgoz::solve_assignment(cost), std::invalid_argument);
}
