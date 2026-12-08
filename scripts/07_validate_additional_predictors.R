# Compare pre-survey predictors using chronological validation.
args <- commandArgs(trailingOnly = TRUE)
folder <- if (length(args)) args[1] else path.expand(
  "data/processed"
)
surveys <- read.csv(file.path(folder, "florida_keys_model_ready.csv"))
colonies <- read.csv(file.path(folder, "florida_keys_colonies_merged.csv"),
                    stringsAsFactors = FALSE)
stopifnot(!anyDuplicated(surveys$survey_id),
          all(surveys$n_outcome_eligible > 0),
          all(surveys$n_bleached + surveys$n_not_bleached == surveys$n_outcome_eligible))
surveys$day <- as.integer(format(as.Date(surveys$survey_date), "%j"))
surveys$peak_gap <- surveys$dhw_max_prior_84d_c_weeks - surveys$dhw_prior_day_c_weeks
stopifnot(all(surveys$peak_gap[!is.na(surveys$peak_gap)] >= -1e-6))

# Species shares come only from earlier years. Pool by NOAA pixel and fall
# back to the region for pixels with no earlier eligible records.
match_survey <- match(colonies$survey_id, surveys$survey_id)
keep <- !is.na(match_survey) & colonies$outcome_eligible == "True" &
  !is.na(colonies$species_code) & nzchar(colonies$species_code)
species <- colonies[keep, "species_code"]
metadata <- surveys[match_survey[keep], c("year", "region", "pixel_id")]
first_year <- min(surveys$year)
common_species <- names(sort(table(species[metadata$year == first_year]),
                             decreasing = TRUE))[1:3]
stopifnot(length(species) > 0, all(!is.na(common_species)))
species_counts <- cbind(total = 1L, sapply(common_species, function(code) as.integer(species == code)))
feature_names <- paste0("historical_species_", seq_along(common_species))
for (feature in feature_names) surveys[[feature]] <- NA_real_
surveys$species_source <- NA_character_
for (year in sort(unique(surveys$year[surveys$year > first_year]))) {
  prior <- metadata$year < year
  current <- which(surveys$year == year)
  pixel <- rowsum(species_counts[prior, , drop = FALSE], metadata$pixel_id[prior])
  region <- rowsum(species_counts[prior, , drop = FALSE], metadata$region[prior])
  counts <- pixel[match(surveys$pixel_id[current], rownames(pixel)), , drop = FALSE]
  fallback <- is.na(counts[, "total"])
  counts[fallback, ] <- region[match(surveys$region[current[fallback]], rownames(region)), ]
  stopifnot(all(is.finite(counts) & counts >= 0), all(counts[, "total"] > 0))
  surveys[current, feature_names] <- counts[, -1, drop = FALSE] / counts[, "total"]
  surveys$species_source[current] <- ifelse(fallback, "Regional history", "Pixel history")
}
cat("Species codes selected from 2005:", common_species, "\n")
print(with(surveys, table(species_source, year >= 2024)))
cat("Missing 84-day maxima:", sum(is.na(surveys$peak_gap)), "\n")
common <- subset(surveys, year > first_year & !is.na(peak_gap))

original <- cbind(n_bleached, n_not_bleached) ~ dhw_prior_day_c_weeks +
  depth_m + sst_mean_prior_28d_c + region + year
with_species <- function(formula) {
  update(formula, paste(". ~ . +", paste(feature_names, collapse = " + ")))
}
models <- list(
  Original = original,
  Timing = update(original, . ~ . + day),
  Heat_history = update(original, . ~ . + peak_gap),
  Timing_and_heat = update(original, . ~ . + day + peak_gap),
  Prior_species = with_species(original),
  Timing_heat_species = with_species(update(original, . ~ . + day + peak_gap))
)
evaluate <- function(train, test, last_year, candidates = models) {
  fits <- lapply(candidates, glm, family = binomial(), data = train, na.action = na.fail)
  fits$Last_10_years <- glm(original, family = binomial(), na.action = na.fail,
                           data = train[train$year >= last_year - 9, ])
  stopifnot(all(vapply(fits, function(f) f$converged && all(is.finite(coef(f))), logical(1))))
  predicted <- lapply(fits, predict, newdata = test, type = "response")
  predicted$Historical_rate <- rep(sum(train$n_bleached) / sum(train$n_outcome_eligible),
                                   nrow(test))
  n <- test$n_outcome_eligible
  b <- test$n_bleached
  do.call(rbind, lapply(names(predicted), function(name) {
    p <- predicted[[name]]
    stopifnot(length(p) == length(n), all(is.finite(p) & p >= 0 & p <= 1))
    data.frame(model = name, year = test$year, n = n, b = b,
               expected = n*p, absolute = abs(b/n-p),
               squared = b*(1-p)^2+(n-b)*p^2)
  }))
}
metrics <- function(d) {
  c(surveys = nrow(d), observed = 100*sum(d$b)/sum(d$n),
    predicted = 100*sum(d$expected)/sum(d$n),
    bias_pp = 100*sum(d$expected-d$b)/sum(d$n),
    brier = sum(d$squared)/sum(d$n), mae_pp = 100*mean(d$absolute))
}
ranking <- function(d, groups = d$model) {
  result <- t(vapply(split(d, groups), metrics, numeric(6)))
  print(result[order(result[, "brier"]), , drop = FALSE])
}
# The first fold has ten complete calendar years of species predictors.
rolling <- do.call(rbind, lapply(2016:2023, function(year) {
  evaluate(common[common$year < year, ], common[common$year == year, ], year-1)
}))
late <- evaluate(subset(common, year <= 2023), subset(common, year >= 2024), 2023)
cat("\nRolling 2016–2023, common survey sample\n")
ranking(rolling)
cat("\nRolling 2016–2022, excluding 2023\n")
ranking(subset(rolling, year < 2023))
cat("\nRolling 2023 only\n")
ranking(subset(rolling, year == 2023))
cat("\nPreviously examined holdout 2024–2026\n")
ranking(late)
cat("\nHoldout by year\n")
ranking(late, list(late$year, late$model))

# Restore the omitted rows for the comparison that needs neither new feature.
cat("\nFull 2024–2026 sample, training-window sensitivity\n")
ranking(evaluate(subset(surveys, year <= 2023), subset(surveys, year >= 2024),
                 2023, candidates = models["Original"]))
