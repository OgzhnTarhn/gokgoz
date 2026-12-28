#pragma once

#include <Eigen/Dense>
#include <vector>

namespace gokgoz {

/// En kucuk toplam maliyetli atama (dikdortgen matris olabilir, O(n^3)).
/// Sonuc[satir] = sutun ya da -1. min(satir, sutun) kadar atama yapilir.
std::vector<int> solve_assignment(const Eigen::MatrixXd& cost);

}  // namespace gokgoz
