# Compare predictors on the same NOAA logger-matched Upper Keys surveys.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 1)
data <- read.csv(args[1])
stopifnot(!anyDuplicated(data$survey_id), all(data$region == "Upper Keys"))
base <- cbind(n_bleached, n_not_bleached) ~ dhw_prior_day_c_weeks +
  sst_mean_prior_28d_c + depth_m + year
formulas <- list(Satellite=base, Plus_logger=update(base,.~.+logger_temp_28d_c),
                 Replace_SST=update(base,.~.-sst_mean_prior_28d_c+logger_temp_28d_c))
results <- do.call(rbind,lapply(2020:2024,function(y){
  train <- subset(data,year<y & year>=y-10)
  test <- subset(data,year==y)
  stopifnot(nrow(test)>0)
  p <- lapply(formulas,function(f) {
    model <- glm(f,binomial(),train,na.action=na.fail)
    stopifnot(model$converged, all(is.finite(coef(model))))
    predict(model,newdata=test,type="response")
  })
  data.frame(year=y, n=test$n_outcome_eligible, b=test$n_bleached, p)
}))
score <- function(rows){
  n <- rows$n
  b <- rows$b
  t(vapply(rows[names(formulas)],function(p) c(
    surveys=nrow(rows), observed_pct=100*sum(b)/sum(n),
    predicted_pct=100*weighted.mean(p,n),
    Brier=sum(b*(1-p)^2+(n-b)*p^2)/sum(n),
    MAE_pp=100*mean(abs(p-b/n))),numeric(5)))
}
print(score(subset(results,year<=2023)))
print(score(subset(results,year==2024)))
