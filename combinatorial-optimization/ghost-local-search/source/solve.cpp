// SPDX-License-Identifier: GPL-3.0-or-later
#include "solver.hpp"
#include "global_constraints/all_different.hpp"
#include <chrono>
#include <cmath>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

using ghost::Variable;
using Vars = std::vector<Variable*>;
using Clock = std::chrono::steady_clock;

class Diagonal final : public ghost::Constraint {
    int distance_;
public:
    Diagonal(int i, int j) : Constraint(std::vector<int>{i, j}), distance_(j - i) {}
    double required_error(const Vars& v) const override {
        return std::abs(v[0]->get_value() - v[1]->get_value()) == distance_;
    }
};

int weighted_sum(const Vars& vars, const std::vector<int>& coeffs) {
    int result = 0;
    for (unsigned i = 0; i < vars.size(); ++i) result += vars[i]->get_value() * coeffs[i];
    return result;
}

class Capacity final : public ghost::Constraint {
    int capacity_;
    std::vector<int> weights_;
public:
    Capacity(const std::vector<Variable>& v, int c, const std::vector<int>& w)
        : Constraint(v), capacity_(c), weights_(w) {}
    double required_error(const Vars& v) const override {
        return std::max(0, weighted_sum(v, weights_) - capacity_);
    }
};

class Profit final : public ghost::Maximize {
    std::vector<int> profits_;
public:
    Profit(const std::vector<Variable>& v, const std::vector<int>& profit)
        : Maximize(v, "profit"), profits_(profit) {}
    double required_cost(const Vars& v) const override { return weighted_sum(v, profits_); }
};

class Builder final : public ghost::ModelBuilder {
    std::string mode_;
    int n_;
    int capacity_;
    std::vector<int> w_, v_;
public:
    Builder(std::string mode, int n, int cap, std::vector<int> weights, std::vector<int> profits)
        : ModelBuilder(mode == "queens"), mode_(mode), n_(n), capacity_(cap),
          w_(weights), v_(profits) {}
    void declare_variables() override {
        if (mode_ == "queens") {
            for (int i=0; i<n_; ++i) create_variable(0, n_, std::to_string(i), i);
        } else {
            create_n_variables(n_, 0, mode_ == "null" ? 4 : 2);
        }
    }
    void declare_constraints() override {
        if (mode_ == "knapsack") {
            constraints.emplace_back(std::make_shared<Capacity>(variables, capacity_, w_));
        } else if (mode_ == "null") {
            constraints.emplace_back(std::make_shared<ghost::global_constraints::AllDifferent>(variables));
        } else {
            for (int i=0; i<n_; ++i)
                for (int j=i+1; j<n_; ++j)
                    constraints.emplace_back(std::make_shared<Diagonal>(i, j));
        }
    }
    void declare_objective() override {
        if (mode_ == "knapsack") objective = std::make_shared<Profit>(variables, v_);
        else ghost::ModelBuilder::declare_objective();
    }
};

int main(int argc, char** argv) {
    if (argc != 5) return 2;
    const std::string mode = argv[1];
    const int n = std::stoi(argv[2]);
    const int millis = std::stoi(argv[3]);
    const unsigned seed = std::stoul(argv[4]);
    int capacity = 0;
    std::vector<int> weights, profits;
    if (mode == "knapsack") {
        weights.resize(n);
        profits.resize(n);
        if (!(std::cin >> capacity)) return 2;
        for (int i=0; i<n; ++i) if (!(std::cin >> weights[i] >> profits[i])) return 2;
    }
    Builder builder(mode, n, capacity, weights, profits);
    ghost::Solver solver(builder);
    ghost::Options options;
    options.parallel_runs = false;
    options.seed = seed;
    double cost = -1;
    std::vector<int> solution;
    const auto start = Clock::now();
    const auto ok = solver.fast_search(cost, solution, std::chrono::milliseconds(millis), options);
    const auto elapsed = std::chrono::duration<double,std::milli>(Clock::now() - start).count();
    std::cout << "@result {\"reported_feasible\":" << (ok ? "true" : "false")
              << ",\"solver_cost\":" << cost << ",\"wall_ms\":" << elapsed << ",\"assignment\":[";
    for (unsigned i=0; i<solution.size(); ++i) std::cout << (i ? "," : "") << solution[i];
    std::cout << "]}\n";
}
