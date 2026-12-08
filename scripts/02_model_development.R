# Fit and evaluate the Florida Keys coral bleaching models.
# Run with Rscript, optionally passing the path to the model-ready CSV.
args <- commandArgs(trailingOnly = TRUE)
input <- if (length(args)) args[[1]] else path.expand(file.path(
  "data/processed",
  "florida_keys_model_ready.csv"
))
coral <- read.csv(input)
predictors <- c("dhw_prior_day_c_weeks", "sst_mean_prior_28d_c",
                "depth_m", "region", "year")
counts <- c("n_bleached", "n_not_bleached")
stopifnot(
  !anyDuplicated(coral$survey_id),
  all(complete.cases(coral[c(predictors, counts)])),
  all(coral$n_bleached >= 0 & coral$n_not_bleached >= 0),
  all(coral$n_bleached + coral$n_not_bleached == coral$n_outcome_eligible),
  all(coral$n_outcome_eligible > 0),
  all(coral$n_bleached == coral$n_partial + coral$n_full),
  all(as.Date(coral$survey_date) - as.Date(coral$satellite_prior_date) == 1)
)

# Keep year numeric so the fitted trend can be evaluated in later years.
train <- subset(coral, year <= 2023)
test <- subset(coral, year >= 2024)
stopifnot(nrow(train) > 0, nrow(test) > 0,
          all(test$region %in% train$region))
train$region <- factor(train$region)
test$region <- factor(test$region, levels = levels(train$region))

output <- if (length(args) >= 2) args[[2]] else "."
dir.create(output, recursive = TRUE, showWarnings = FALSE)

train$year_centered <- train$year - 2023
test$year_centered <- test$year - 2023
train$prevalence <- 100 * train$n_bleached / train$n_outcome_eligible
full_linear <- lm(prevalence ~ dhw_prior_day_c_weeks +
  sst_mean_prior_28d_c + depth_m + region + year_centered, data = train)
linear <- step(full_linear, direction = "backward", trace = 0)
print(linear$anova)

logistic <- glm(
  cbind(n_bleached, n_not_bleached) ~ dhw_prior_day_c_weeks +
    sst_mean_prior_28d_c + depth_m + region + year_centered,
  data = train, family = binomial()
)
stopifnot(logistic$converged, all(is.finite(coef(linear))),
          all(is.finite(coef(logistic))))

# Cluster scores by the matched NOAA pixel, keeping grouped counts intact.
coefficient_table <- function(model, residual, weights) {
  design <- model.matrix(model)
  bread <- solve(crossprod(design, design * weights))
  scores <- rowsum(design * residual, train$pixel_id)
  groups <- nrow(scores)
  correction <- groups / (groups - 1) *
    (nrow(design) - 1) / (nrow(design) - ncol(design))
  se <- sqrt(diag(correction * bread %*% crossprod(scores) %*% bread))
  critical <- qt(0.975, groups - 1)
  estimate <- coef(model)
  data.frame(term = names(estimate), estimate, se,
             lower = estimate - critical * se, upper = estimate + critical * se,
             row.names = NULL)
}

logit_p <- fitted(logistic)
logistic_coefs <- coefficient_table(
  logistic, train$n_bleached - train$n_outcome_eligible * logit_p,
  train$n_outcome_eligible * logit_p * (1 - logit_p)
)
logistic_coefs[c("estimate", "lower", "upper")] <-
  exp(logistic_coefs[c("estimate", "lower", "upper")])
linear_coefs <- coefficient_table(linear, residuals(linear), rep(1, nrow(train)))
print(linear_coefs)
print(logistic_coefs)
cat("Training clusters:", length(unique(train$pixel_id)),
    "| Pearson dispersion:", sum(residuals(logistic, type = "pearson")^2) /
      df.residual(logistic), "| Linear adjusted R2:", summary(linear)$adj.r.squared,
    "| DHW-SST training correlation:",
    cor(train$dhw_prior_day_c_weeks, train$sst_mean_prior_28d_c), "\n")

predictions <- function(data, stage) {
  data.frame(
    year = data$year, stage = stage, n = data$n_outcome_eligible,
    survey_id = data$survey_id, longitude = data$longitude, latitude = data$latitude,
    survey_date = data$survey_date, region = data$region,
    dhw = data$dhw_prior_day_c_weeks,
    bleached = data$n_bleached, linear = predict(linear, data) / 100,
    logistic = predict(logistic, data, type = "response")
  )
}
fitted_data <- predictions(train, "Fitted")
held_out <- predictions(test, "Held out")

# An extrapolation illustration holds the latest sampled conditions and
# weights fixed, then changes only the year. There is no observed outcome.
scenario <- subset(test, year == max(test$year))
scenario$year <- scenario$year + 1
scenario$year_centered <- scenario$year - 2023
scenario$n_bleached <- NA_integer_
extrapolated <- predictions(scenario, "Extrapolated scenario")

baseline <- sum(train$n_bleached) / sum(train$n_outcome_eligible)
observed <- held_out$bleached / held_out$n
clip <- function(p) pmax(0, pmin(1, p))
brier <- function(p) {
  sum(held_out$bleached * (1 - p)^2 +
      (held_out$n - held_out$bleached) * p^2) / sum(held_out$n)
}
holdout_predictions <- list(
  "Historical rate" = rep(baseline, nrow(held_out)),
  "Linear" = held_out$linear,
  "Logistic" = held_out$logistic
)
metrics <- t(vapply(holdout_predictions, function(p) {
  c(mean_prediction = weighted.mean(p, held_out$n),
    brier = brier(clip(p)),
    survey_mae_pp = 100 * mean(abs(observed - p)),
    outside_bounds = sum(p < 0 | p > 1))
}, numeric(4)))
print(metrics)
print(with(train, tapply(n_bleached == 0, year, mean)))
cat("Zero-bleaching surveys (training):", sum(train$n_bleached == 0),
    "| Holdout bleaching rate:", weighted.mean(observed, held_out$n),
    "| Last survey:", as.character(max(as.Date(test$survey_date))), "\n")
print(aggregate(n ~ stage, rbind(fitted_data, held_out), sum))
print(table(test$year, test$source))
print(table(train$year, train$source))

# Keep the original model layers and add the final rolling prediction rule.
map_predictions <- rbind(fitted_data, held_out, extrapolated)
new_columns <- c("rolling_logistic", "rolling_historical", "rolling_blend")
map_predictions[new_columns] <- NA_real_
for (prediction_year in 2016:2027) {
  prior <- coral[coral$year < prediction_year, ]
  recent <- prior[prior$year >= prediction_year - 10, ]
  target <- if (prediction_year == 2027) scenario else coral[coral$year == prediction_year, ]
  rows <- which(map_predictions$year == prediction_year)
  stopifnot(identical(map_predictions$survey_id[rows], target$survey_id))
  recent$year_centered <- recent$year - 2023
  target$year_centered <- target$year - 2023
  rolling_model <- update(logistic, data = recent)
  probability <- predict(rolling_model, newdata = target, type = "response")
  historical_rate <- sum(prior$n_bleached) / sum(prior$n_outcome_eligible)
  stopifnot(rolling_model$converged, all(is.finite(probability)))
  map_predictions$rolling_logistic[rows] <- probability
  map_predictions$rolling_historical[rows] <- historical_rate
  map_predictions$rolling_blend[rows] <- 0.75 * probability + 0.25 * historical_rate
}
# Choose a fixed weight by minimizing pooled colony-level Brier loss on
# the 2016–2023 predictions, each generated without its own year's outcomes.
calibration <- subset(map_predictions, year >= 2016 & year <= 2023)
difference <- calibration$rolling_logistic - calibration$rolling_historical
denominator <- sum(calibration$n * difference^2)
stopifnot(denominator > 0)
weight <- sum(difference * (calibration$bleached -
  calibration$n * calibration$rolling_historical)) / denominator
weight <- max(0, min(1, weight))
map_predictions$learned_logistic_weight <- weight
map_predictions$learned_blend <- weight * map_predictions$rolling_logistic +
  (1 - weight) * map_predictions$rolling_historical

scores <- function(rows) {
  variants <- c("rolling_logistic", "rolling_historical", "rolling_blend", "learned_blend")
  t(vapply(rows[variants], function(p) {
    n <- rows$n
    b <- rows$bleached
    c(brier = sum(b*(1-p)^2 + (n-b)*p^2)/sum(n),
      mae_pp = 100*mean(abs(p-b/n)),
      predicted_pct = 100*weighted.mean(p,n))
  }, numeric(3)))
}
cat("\nLearned logistic weight:", weight, "\n")
cat("Weight-selection period, 2016–2023:\n")
print(scores(subset(map_predictions, year >= 2016 & year <= 2023)))
cat("Later-period evaluation, 2024–2026:\n")
print(scores(subset(map_predictions, year >= 2024 & year <= 2026)))
for (y in 2024:2026) {
  cat("Evaluation year ", y, ":\n", sep="")
  print(scores(map_predictions[map_predictions$year == y, ]))
}
write.csv(map_predictions, file.path(output, "survey_predictions.csv"), row.names = FALSE)

print(drop1(full_linear)[, c("Df", "AIC")])
cat("Out-of-bounds fitted linear predictions:",
    sum(fitted_data$linear < 0 | fitted_data$linear > 1), "\n")

# The determinant ratio gives the generalized VIF for multi-column terms.
term_columns <- attr(model.matrix(linear), "assign")[-1]
coefficient_cor <- cov2cor(vcov(linear)[-1, -1])
gvif <- vapply(seq_along(attr(terms(linear), "term.labels")), function(term) {
  columns <- term_columns == term
  det(coefficient_cor[columns, columns, drop = FALSE]) *
    det(coefficient_cor[!columns, !columns, drop = FALSE]) / det(coefficient_cor)
}, numeric(1))
term_df <- as.vector(table(term_columns))
print(data.frame(term = attr(terms(linear), "term.labels"),
                 df = term_df, gvif = gvif,
                 adjusted_gvif = gvif^(1 / (2 * term_df))))
print(tapply(residuals(linear), cut(fitted(linear),
      unique(quantile(fitted(linear), seq(0, 1, by = 0.25))),
      include.lowest = TRUE), sd))
