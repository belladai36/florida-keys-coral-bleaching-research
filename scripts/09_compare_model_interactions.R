# Fit main-effects and pairwise alternatives on identical chronological folds.
args <- commandArgs(trailingOnly = TRUE)
input <- if (length(args)) args[1] else path.expand(
  "data/processed/florida_keys_model_ready.csv"
)
output <- if (length(args) >= 2) args[2] else "."
data <- read.csv(input)
data$prevalence <- 100*data$n_bleached/data$n_outcome_eligible
data$year_centered <- data$year-2023
predictors <- c(DHW="dhw_prior_day_c_weeks", Depth="depth_m",
                SST="sst_mean_prior_28d_c", Region="region", Year="year_centered")
pairs <- combn(names(predictors), 2, simplify=FALSE)
names(pairs) <- vapply(pairs, paste, collapse=" x ", FUN.VALUE=character(1))
terms <- c(list("Main effects"=character()), pairs)
fit <- function(training, test, candidates=names(terms)) {
  prediction <- lapply(c("MLR","Logistic"), function(method) {
    response <- if (method=="MLR") "prevalence" else "cbind(n_bleached, n_not_bleached)"
    original <- reformulate(unname(predictors), response)
    if (method=="MLR") {
      original <- formula(step(lm(original, data=training), direction="backward", trace=0))
    }
    do.call(rbind, lapply(candidates, function(candidate) {
      pair <- terms[[candidate]]
      spec <- if (length(pair)) update(original, paste(". ~ . +",
        paste(predictors[pair], collapse="*"))) else original
      model <- if (method=="MLR") lm(spec, data=training) else glm(spec, data=training, family=binomial())
      p <- predict(model, test, type="response")
      if (method=="MLR") p <- p/100
      stopifnot(length(p)==nrow(test), all(is.finite(p)))
      data.frame(method=method, candidate=candidate, year=test$year,
                 n=test$n_outcome_eligible, b=test$n_bleached, p=p)
    }))
  })
  do.call(rbind,prediction)
}
summarize <- function(data, by) {
  aggregate <- lapply(split(data,by,drop=TRUE), function(d) {
    q <- pmin(1,pmax(0,d$p))
    data.frame(method=d$method[1], candidate=d$candidate[1],
               mae=100*mean(abs(d$p-d$b/d$n)),
               brier=sum(d$b*(1-q)^2+(d$n-d$b)*q^2)/sum(d$n),
               predicted=100*weighted.mean(d$p,d$n))
  })
  do.call(rbind,aggregate)
}
rolling <- do.call(rbind,lapply(2012:2023,function(y)
  fit(data[data$year<y,], data[data$year==y,])))
results <- summarize(rolling,list(rolling$method,rolling$candidate))
print(results[order(results$method,results$brier),],row.names=FALSE)
best <- sapply(split(subset(results,candidate!="Main effects"), subset(results,candidate!="Main effects")$method),
                function(t) t$candidate[which.min(t$brier)])
train <- subset(data,year<=2023)
test <- subset(data,year>=2024)
late <- fit(train,test,unique(c("Main effects",best)))
late <- subset(late,candidate=="Main effects" | candidate==best[method])
print(summarize(late,list(late$method,late$candidate)),row.names=FALSE)

# Independently rebuild the forecast blend with data available through 2023.
base <- sum(train$n_bleached)/sum(train$n_outcome_eligible)
recent <- glm(reformulate(unname(predictors),"cbind(n_bleached, n_not_bleached)"),
              family=binomial(),data=subset(train,year>=2014))
holdout <- data.frame(year=test$year, colonies=test$n_outcome_eligible,
                      observed=test$n_bleached/test$n_outcome_eligible,
                      logistic=predict(recent,test,type="response"), historical=base)
holdout$blend <- .75*holdout$logistic+.25*base
annual <- do.call(rbind,lapply(split(holdout,holdout$year),function(d){
  rates <- vapply(d[c("observed","logistic","historical","blend")],
                  weighted.mean,numeric(1),w=d$colonies)
  data.frame(year=d$year[1],as.list(rates))
}))
print(annual,row.names=FALSE)
write.csv(results,file.path(output,"interaction_screen.csv"),row.names=FALSE)
write.csv(annual,file.path(output,"blend_annual.csv"),row.names=FALSE)

# Update the logistic fit and the pooled historical rate before each test year.
rolling_late <- do.call(rbind,lapply(2024:2026,function(y) {
  earlier <- subset(data,year<y)
  next_year <- subset(data,year==y)
  historical <- sum(earlier$n_bleached)/sum(earlier$n_outcome_eligible)
  model <- glm(reformulate(unname(predictors),"cbind(n_bleached, n_not_bleached)"),
               family=binomial(),data=subset(earlier,year>=y-10),na.action=na.fail)
  logistic <- predict(model,next_year,type="response")
  stopifnot(model$converged, all(is.finite(logistic)))
  data.frame(year=y,n=next_year$n_outcome_eligible,b=next_year$n_bleached,
             logistic=logistic,historical=historical,blend=.75*logistic+.25*historical)
}))
rolling_annual <- do.call(rbind,lapply(split(rolling_late,rolling_late$year),function(d) {
  data.frame(year=d$year[1],observed=sum(d$b)/sum(d$n),
             logistic=weighted.mean(d$logistic,d$n),historical=d$historical[1],
             blend=weighted.mean(d$blend,d$n))
}))
print(rolling_annual,row.names=FALSE)
print(t(vapply(rolling_late[c("logistic","historical","blend")],function(p) {
  n <- rolling_late$n
  b <- rolling_late$b
  c(brier=sum(b*(1-p)^2+(n-b)*p^2)/sum(n),mae=100*mean(abs(p-b/n)),
    predicted_pct=100*weighted.mean(p,n))
},numeric(3))))
write.csv(rolling_annual,file.path(output,"rolling_blend_annual.csv"),row.names=FALSE)
