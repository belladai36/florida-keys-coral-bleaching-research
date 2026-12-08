# Build the Florida Keys interactive map. Keep survey_map_template.html
# and survey_predictions.csv in the same directory as this script.
# Usage: Rscript 05_interactive_map.R [--open]
# Optional positional arguments: predictions CSV, output HTML file.

script_dir <- function() {
  file_flag <- grep("^--file=", commandArgs(), value = TRUE)
  if (length(file_flag)) {
    return(dirname(normalizePath(sub("^--file=", "", file_flag[1]))))
  }
  if (!is.null(sys.frame(1)$ofile)) {
    return(dirname(normalizePath(sys.frame(1)$ofile)))
  }
  getwd()
}

build_map <- function(predictions_file, template_file, output_file) {
  if (!requireNamespace("jsonlite", quietly = TRUE)) {
    stop('Install jsonlite with install.packages("jsonlite"), then rerun.')
  }
  if (!file.exists(predictions_file) || !file.exists(template_file)) {
    stop("Unzip the map bundle and keep the R script, HTML template, and predictions CSV together.")
  }
  predictions <- read.csv(predictions_file, stringsAsFactors = FALSE)
  required <- c("year", "stage", "n", "longitude", "latitude",
                "survey_date", "region", "bleached", "linear", "logistic", "dhw",
                "rolling_logistic", "rolling_historical", "rolling_blend",
                "learned_blend", "learned_logistic_weight")
  if (!all(required %in% names(predictions))) {
    stop("Regenerate survey_predictions.csv with 02_model_development.R.")
  }
  if (!identical(sort(unique(predictions$year)), 2005:2027)) {
    stop("The map expects the project prediction years 2005–2027.")
  }
  stopifnot(all(predictions$n > 0),
            all(is.finite(predictions$longitude)),
            all(is.finite(predictions$latitude)),
            all(is.finite(predictions$dhw) & predictions$dhw >= 0),
            all(is.finite(predictions$linear)),
            all(is.finite(predictions$logistic)),
            all(is.na(predictions$bleached) == (predictions$year == 2027)))

  final_columns <- predictions[c("rolling_logistic", "rolling_historical", "rolling_blend", "learned_blend")]
  has_rolling <- predictions$year >= 2016
  stopifnot(all(is.na(final_columns[!has_rolling, ])),
            all(final_columns[has_rolling, ] >= 0 & final_columns[has_rolling, ] <= 1))

  weight <- unique(predictions$learned_logistic_weight)
  stopifnot(length(weight) == 1, is.finite(weight), weight >= 0, weight <= 1)

  # Match the Mercator view used by the embedded Natural Earth coastline.
  radians <- pi / 180
  mercator_y <- function(latitude) log(tan(pi / 4 + latitude * radians / 2))
  map_x <- round(350 + 16600 * (predictions$longitude + 81.07) * radians, 1)
  map_y <- round(222 - 16600 *
    (mercator_y(predictions$latitude) - mercator_y(24.92)), 1)
  stopifnot(all(map_x >= 0 & map_x <= 700), all(map_y >= 0 & map_y <= 444))

  surveys <- lapply(seq_len(nrow(predictions)), function(i) {
    with(predictions, list(
      map_x[i], map_y[i], longitude[i], latitude[i], survey_date[i],
      region[i], n[i], bleached[i], round(100 * linear[i], 2),
      round(100 * logistic[i], 2), round(dhw[i], 3),
      round(100 * rolling_logistic[i], 5), round(100 * rolling_historical[i], 5),
      round(100 * rolling_blend[i], 5), round(100 * learned_blend[i], 5)
    ))
  })
  by_year <- split(surveys, predictions$year)
  data <- jsonlite::toJSON(by_year, auto_unbox = TRUE, na = "null", digits = 7)
  html <- paste(readLines(template_file, warn = FALSE, encoding = "UTF-8"),
                collapse = "\n")
  stopifnot(grepl("__SURVEY_DATA__", html, fixed = TRUE))
  html <- sub("__LOGISTIC_WEIGHT__", sprintf("%.1f", 100 * weight), html, fixed = TRUE)
  writeLines(sub("__SURVEY_DATA__", data, html, fixed = TRUE),
             output_file, useBytes = TRUE)
  normalizePath(output_file)
}

directory <- script_dir()
arguments <- commandArgs(trailingOnly = TRUE)
open_map <- "--open" %in% arguments || interactive()
paths <- arguments[arguments != "--open"]
if (length(paths) > 2) stop("Usage: Rscript 05_interactive_map.R [predictions.csv] [map.html] [--open]")
input <- if (length(paths) >= 1) paths[[1]] else file.path(directory, "survey_predictions.csv")
output <- if (length(paths) >= 2) paths[[2]] else file.path(directory, "florida_keys_interactive_map.html")
map <- build_map(input, file.path(directory, "survey_map_template.html"), output)
message("Map written to ", map)
if (open_map) {
  # Pass a file URL to RStudio and other browser handlers, including paths with spaces.
  file_url <- paste0("file://", utils::URLencode(map, reserved = FALSE))
  utils::browseURL(file_url)
}
