# Load the cleaned survey data
coral <- read.csv(
  "data/processed/florida_keys_model_ready.csv",
  stringsAsFactors = FALSE
)

# Set dates and categorical variables
coral$survey_date <- as.Date(coral$survey_date)
coral$satellite_prior_date <- as.Date(coral$satellite_prior_date)
coral$region <- factor(coral$region)

# Check the number of surveys and geographic coverage
nrow(coral)
table(coral$region)
range(coral$survey_date)

# Confirm every satellite match is exactly one day before the survey
table(as.integer(coral$survey_date - coral$satellite_prior_date))

# View the main variables
View(coral[c(
  "survey_date",
  "region",
  "bleaching_prevalence_pct",
  "dhw_prior_day_c_weeks",
  "depth_m",
  "sst_mean_prior_28d_c"
)])

summary(coral[c(
  "bleaching_prevalence_pct",
  "dhw_prior_day_c_weeks",
  "depth_m",
  "sst_mean_prior_28d_c"
)])

# Display three plots together
par(mfrow = c(1, 3))

hist(
  coral$bleaching_prevalence_pct,
  breaks = 30,
  main = "Observed Bleaching",
  xlab = "Colonies bleached (%)",
  col = "coral",
  border = "white"
)

hist(
  coral$dhw_prior_day_c_weeks,
  breaks = 30,
  main = "Ocean Heat Stress",
  xlab = "DHW (°C-weeks)",
  col = "skyblue",
  border = "white"
)

hist(
  coral$depth_m,
  breaks = 25,
  main = "Survey Depth",
  xlab = "Depth (meters)",
  col = "turquoise",
  border = "white"
)

# Restore the normal plot layout
par(mfrow = c(1, 1))

png(
  filename = "outputs/distributions.png",
  width = 2400,
  height = 900,
  res = 200
)

par(mfrow = c(1, 3), mar = c(5, 4, 3, 1))

hist(
  coral$bleaching_prevalence_pct,
  breaks = 30,
  main = "Observed Bleaching",
  xlab = "Colonies bleached (%)",
  col = "coral",
  border = "white"
)

hist(
  coral$dhw_prior_day_c_weeks,
  breaks = 30,
  main = "Ocean Heat Stress",
  xlab = "DHW (°C-weeks)",
  col = "skyblue",
  border = "white"
)

hist(
  coral$depth_m,
  breaks = 25,
  main = "Survey Depth",
  xlab = "Depth (meters)",
  col = "turquoise",
  border = "white"
)

dev.off()

region_colors <- c(
  "Lower Keys" = "#0072B2",
  "Middle Keys" = "#D55E00",
  "Upper Keys" = "#009E73"
)

png(
  "outputs/bleaching_vs_dhw.png",
  width = 1800,
  height = 1200,
  res = 200
)

plot(
  coral$dhw_prior_day_c_weeks,
  coral$bleaching_prevalence_pct,
  col = adjustcolor(
    region_colors[as.character(coral$region)],
    alpha.f = 0.35
  ),
  pch = 16,
  cex = 0.7,
  xlab = "Previous-day heat stress: DHW (°C-weeks)",
  ylab = "Surveyed colonies bleached (%)",
  main = "Observed Bleaching versus Ocean Heat Stress"
)

legend(
  "topright",
  legend = names(region_colors),
  col = region_colors,
  pch = 16,
  bty = "n"
)

dev.off()

numeric_predictors <- coral[c(
  "dhw_prior_day_c_weeks",
  "depth_m",
  "year",
  "sst_mean_prior_28d_c"
)]

correlation_matrix <- cor(
  numeric_predictors,
  use = "complete.obs"
)

round(correlation_matrix, 2)

# Save the results
write.csv(
  correlation_matrix,
  "outputs/predictor_correlations.csv"
)
