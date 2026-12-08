# Run in RStudio. This imports the cleaned files; Python performs the raw NetCDF merge.
project_dir <- "."
# To reproduce cleaning from R, uncomment the next line (Python needs pandas/numpy/scipy):
# system2("python3", shQuote(file.path(project_dir, "scripts", "clean_merge_coral.py")))

all_surveys <- read.csv(file.path(project_dir, "data/processed/florida_keys_merged_final.csv"),
                        stringsAsFactors = FALSE, na.strings = "")
model_data <- read.csv(file.path(project_dir, "data/processed/florida_keys_model_ready.csv"),
                       stringsAsFactors = FALSE, na.strings = "")
for (column in c("survey_date", "satellite_prior_date", "satellite_same_day_date")) {
  all_surveys[[column]] <- as.Date(all_surveys[[column]])
  model_data[[column]] <- as.Date(model_data[[column]])
}
model_data$region <- factor(model_data$region)
stopifnot(!anyDuplicated(all_surveys$survey_id))
stopifnot(all(as.integer(model_data$survey_date - model_data$satellite_prior_date) == 1L))
stopifnot(all(model_data$n_bleached + model_data$n_not_bleached == model_data$n_outcome_eligible))
stopifnot(all(model_data$bleaching_prevalence_pct >= 0 & model_data$bleaching_prevalence_pct <= 100))
print(table(model_data$year, model_data$region))
print(summary(model_data[c("bleaching_prevalence_pct", "dhw_prior_day_c_weeks", "depth_m", "sst_mean_prior_28d_c")]))

# Later: MLR uses bleaching_prevalence_pct.
# Grouped binomial logistic regression uses cbind(n_bleached, n_not_bleached).
# Reserve later years BEFORE fitting/selection. Do not use outcome-derived fields as predictors.
