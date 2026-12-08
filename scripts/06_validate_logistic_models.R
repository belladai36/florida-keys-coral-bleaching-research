# Compare logistic specifications using expanding-window, next-year validation.
args <- commandArgs(trailingOnly = TRUE)
input <- if (length(args)) args[1] else path.expand(
  "data/processed/florida_keys_model_ready.csv"
)
output <- if (length(args) >= 2) args[2] else "."
survey <- read.csv(input)
stopifnot(!anyDuplicated(survey$survey_id), all(survey$n_outcome_eligible > 0),
          all(survey$n_bleached + survey$n_not_bleached == survey$n_outcome_eligible))
formulas <- list(
  Original = cbind(n_bleached, n_not_bleached) ~ dhw + depth + sst_mean_prior_28d_c + region + year,
  Interaction = cbind(n_bleached, n_not_bleached) ~ dhw * depth + sst_mean_prior_28d_c + region + year,
  Spline = cbind(n_bleached, n_not_bleached) ~ splines::ns(dhw, df = 3) + depth +
    sst_mean_prior_28d_c + region + year
)
fit_models <- function(train) {
  centers <- colMeans(train[c("dhw_prior_day_c_weeks", "depth_m")])
  center <- function(data) {
    data$dhw <- data$dhw_prior_day_c_weeks - centers[1]
    data$depth <- data$depth_m - centers[2]
    data
  }
  models <- lapply(formulas, glm, family = binomial(), data = center(train), na.action = na.fail)
  stopifnot(all(vapply(models, function(model) model$converged &&
    all(is.finite(coef(model))), logical(1))))
  list(models = models, center = center,
       baseline = sum(train$n_bleached) / sum(train$n_outcome_eligible))
}
evaluate <- function(fit, data) {
  predictions <- lapply(fit$models, predict, newdata = fit$center(data), type = "response")
  predictions$Historical <- rep(fit$baseline, nrow(data))
  n <- data$n_outcome_eligible
  b <- data$n_bleached
  do.call(rbind, lapply(names(predictions), function(name) {
    p <- predictions[[name]]
    stopifnot(length(p) == length(n), all(is.finite(p) & p >= 0 & p <= 1))
    data.frame(model = name, year = data$year, n = n, bleached = b, probability = p,
               squared_error = b * (1 - p)^2 + (n - b) * p^2,
               absolute_error = abs(b/n - p))
  }))
}
metrics <- function(rows) {
  c(surveys = nrow(rows), observed = 100 * sum(rows$bleached) / sum(rows$n),
    predicted = 100 * weighted.mean(rows$probability, rows$n),
    bias_pp = 100 * (weighted.mean(rows$probability, rows$n) - sum(rows$bleached)/sum(rows$n)),
    brier = sum(rows$squared_error)/sum(rows$n), mae_pp = 100 * mean(rows$absolute_error))
}
summarize <- function(rows, groups) {
  as.data.frame(t(vapply(split(rows, groups), metrics, numeric(6))))
}
rolling <- do.call(rbind, lapply(2012:2023, function(year) {
  evaluate(fit_models(survey[survey$year < year, ]),
           survey[survey$year == year, ])
}))
train <- subset(survey, year <= 2023)
fit <- fit_models(train)
holdout <- evaluate(fit, subset(survey, year >= 2024))
cat("\nRolling 2012–2023\n")
print(summarize(rolling, rolling$model))
cat("\nRolling sensitivity 2015–2023\n")
late <- subset(rolling, year >= 2015)
print(summarize(late, late$model))
cat("\nRolling by year\n")
print(summarize(rolling, list(rolling$year, rolling$model)))
cat("\nHoldout 2024–2026\n")
print(summarize(holdout, holdout$model))
print(summarize(holdout, list(holdout$year, holdout$model)))

before_2023 <- subset(survey, year < 2023)
during_2023 <- subset(survey, year == 2023)
max_prior_dhw <- max(before_2023$dhw_prior_day_c_weeks)
cat("\n2023 surveys above prior training maximum DHW:",
    sum(during_2023$dhw_prior_day_c_weeks > max_prior_dhw), "of", nrow(during_2023),
    "| prior maximum:", max_prior_dhw, "\n")

gvif <- function(model) {
  terms <- attr(model.matrix(model), "assign")[-1]
  corr <- cov2cor(vcov(model)[-1,-1])
  values <- vapply(unique(terms), function(term) {
    i <- terms == term
    det(corr[i,i,drop=FALSE]) * det(corr[!i,!i,drop=FALSE]) / det(corr)
  }, numeric(1))
  df <- as.numeric(table(terms))
  data.frame(term = attr(terms(model), "term.labels"), df = df, gvif = values,
             adjusted = values^(1/(2*df)))
}
cat("\nLogistic collinearity\n")
print(lapply(fit$models, gvif))

interaction <- fit$models$Interaction
x <- model.matrix(interaction)
p <- fitted(interaction)
n <- train$n_outcome_eligible
bread <- solve(crossprod(x, x * (n*p*(1-p))))
score <- rowsum(x * (train$n_bleached - n*p), train$pixel_id)
g <- nrow(score)
covariance <- g/(g-1) * (nrow(x)-1)/(nrow(x)-ncol(x)) *
  bread %*% crossprod(score) %*% bread
term <- "dhw:depth"
beta <- coef(interaction)[term]
ci <- beta + c(-1,1) * qt(.975, g-1) * sqrt(covariance[term,term])
cat("\nInteraction log-odds coefficient and 95% pixel-clustered CI:\n")
print(c(estimate = unname(beta), lower = ci[1], upper = ci[2], pixels = g))

depths <- quantile(train$depth_m,c(.10,.50,.90))
dhw_range <- seq(0,quantile(train$dhw_prior_day_c_weeks,.95), length.out=101)
grid <- expand.grid(dhw_prior_day_c_weeks=dhw_range, depth_m=unname(depths),
                    sst_mean_prior_28d_c=median(train$sst_mean_prior_28d_c),
                    region="Lower Keys", year=2023)
grid$predicted <- predict(interaction, newdata=fit$center(grid), type="response")
cat("\nIllustrative predicted prevalence at 0 and upper plotted DHW by depth:\n")
print(grid[grid$dhw_prior_day_c_weeks %in% range(dhw_range), ])
grDevices::cairo_pdf(file.path(output,"dhw_depth_interaction.pdf"), width=7.5, height=5.2)
par(mar=c(5,5,2.8,1), oma=c(1.2,0,0,0))
colors <- c("#166C75","#865915","#72448B")
matplot(dhw_range, matrix(100*grid$predicted, ncol=3), type="l", lwd=2.5,
        lty=1:3, col=colors, ylim=c(0,100),
        xlab="Previous-day Degree Heating Weeks (°C-weeks)",
        ylab="Predicted bleaching (%)", main="DHW × depth in grouped logistic regression")
legend("topleft", legend=sprintf("%.1f m", depths), col=colors,
       lty=1:3, lwd=2.5, bty="n", title="Survey depth")
mtext(sprintf("Lower Keys, 2023, SST fixed at %.1f °C. Curves show fitted means.",
      median(train$sst_mean_prior_28d_c)), side=1, outer=TRUE, line=0, cex=.8)
invisible(dev.off())

# Screen one interaction at a time, preserving the original main effects.
pairs <- combn(c("dhw", "depth", "sst_mean_prior_28d_c", "region", "year"), 2,
               simplify = FALSE)
labels <- vapply(pairs, paste, collapse = " × ", FUN.VALUE = character(1))
formulas <- c(formulas["Original"], setNames(lapply(pairs, function(pair) {
  update(formulas$Original, paste(". ~ . +", paste(pair, collapse = ":")))
}), labels))
screen <- do.call(rbind, lapply(2012:2023, function(year) {
  evaluate(fit_models(survey[survey$year < year, ]), survey[survey$year == year, ])
}))
rank_models <- function(rows) {
  results <- summarize(rows, rows$model)
  results[order(results$brier), ]
}
cat("\nAll pairwise interactions, rolling 2012–2023\n")
print(rank_models(screen))
cat("\nSensitivity: rolling years 2015–2023\n")
print(rank_models(subset(screen, year >= 2015)))
cat("\nSensitivity: rolling years 2012–2022\n")
print(rank_models(subset(screen, year <= 2022)))

# The late holdout has already been examined. Evaluate only the selected
# candidate here and keep the historical rate and original model as benchmarks.
winner <- intersect(rownames(rank_models(screen)), labels)[1]
formulas <- formulas[c("Original", winner)]
cat("\nTop interaction:", winner, "\n")
selected_holdout <- evaluate(fit_models(train), subset(survey, year >= 2024))
print(rank_models(selected_holdout))
print(summarize(selected_holdout, list(selected_holdout$year, selected_holdout$model)))
cat("\nYearly paired Brier score change, top interaction minus original\n")
paired <- subset(screen, model %in% c("Original", winner))
yearly <- summarize(paired, list(paired$year, paired$model))
a <- yearly[grepl(paste0(".", winner), rownames(yearly), fixed = TRUE), "brier"]
b <- yearly[endsWith(rownames(yearly), ".Original"), "brier"]
print(setNames(a-b, 2012:2023))
