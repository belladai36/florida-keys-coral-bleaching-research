# Compare forecasting rules with the same surveys and no future outcomes.
args <- commandArgs(trailingOnly = TRUE)
input <- if (length(args)) args[1] else path.expand(
  "data/processed/florida_keys_model_ready.csv"
)
surveys <- read.csv(input)
formula <- cbind(n_bleached, n_not_bleached) ~ dhw_prior_day_c_weeks +
  depth_m + sst_mean_prior_28d_c + region + year
stopifnot(!anyDuplicated(surveys$survey_id), all(surveys$n_outcome_eligible > 0),
          all(surveys$n_bleached + surveys$n_not_bleached == surveys$n_outcome_eligible))
predict_rules <- function(train, test) {
  historical <- sum(train$n_bleached)/sum(train$n_outcome_eligible)
  p <- list(Historical = rep(historical, nrow(test)))
  for (window in c(Inf, 5, 10, 15)) {
    keep <- train$year > max(train$year) - window
    for (trend in c(TRUE, FALSE)) {
      spec <- if (trend) formula else update(formula, . ~ . - year)
      model <- glm(spec, family = binomial(), data = train[keep, ], na.action = na.fail)
      stopifnot(model$converged, all(is.finite(coef(model))))
      estimate <- predict(model, newdata = test, type = "response")
      label <- sprintf("%s years%s", window, if (trend) "" else ", no trend")
      p[[label]] <- estimate
    }
  }
  for (weight in c(.25,.50,.75)) {
    p[[sprintf("10 years, %.0f%% logistic", 100*weight)]] <-
      weight*p[["10 years"]] + (1-weight)*historical
  }
  p <- as.data.frame(p, check.names = FALSE)
  stopifnot(nrow(p) == nrow(test), all(is.finite(as.matrix(p))),
            all(as.matrix(p) >= 0 & as.matrix(p) <= 1))
  p
}
make_predictions <- function(train, test) {
  rules <- predict_rules(train, test)
  data.frame(year = test$year, survey_id = test$survey_id,
             bleached = test$n_bleached, eligible = test$n_outcome_eligible,
             rules, check.names = FALSE)
}
score <- function(d) {
  b <- d$bleached
  n <- d$eligible
  scores <- t(vapply(d[-(1:4)], function(p) {
    c(brier = sum(b*(1-p)^2+(n-b)*p^2)/sum(n),
      mae_pp = 100*mean(abs(p-b/n)),
      bias_pp = 100*sum(n*p-b)/sum(n),
      predicted_pct = 100*weighted.mean(p,n))
  }, numeric(4)))
  scores[order(scores[,"brier"]), , drop=FALSE]
}
# Each fold trains on all data available before that year.
rolling <- do.call(rbind, lapply(2016:2023, function(y)
  make_predictions(subset(surveys, year < y), subset(surveys, year == y))))
holdout <- make_predictions(subset(surveys, year <= 2023), subset(surveys, year >= 2024))
cat("Rolling 2016–2023\n"); print(score(rolling))
cat("\nRolling 2016–2022\n"); print(score(subset(rolling, year < 2023)))
cat("\nReused 2024–2026 holdout\n"); print(score(holdout))
for (y in 2024:2026) {
  cat("\nHoldout year ", y, "\n", sep = "")
  print(score(subset(holdout, year == y)))
}
