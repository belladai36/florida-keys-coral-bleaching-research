from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
P=Path(__file__).resolve().parents[1];D=Document();s=D.sections[0]
s.page_width=Inches(8.5);s.page_height=Inches(11)
s.top_margin=s.bottom_margin=Inches(.75);s.left_margin=s.right_margin=Inches(.8)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Caption']:
 st=D.styles[name];st.font.name='Calibri';st.font.color.rgb=RGBColor(0,0,0)
D.styles['Normal'].font.size=Pt(11);D.styles['Normal'].paragraph_format.space_after=Pt(7)
D.styles['Normal'].paragraph_format.line_spacing=1.08
D.styles['Title'].font.size=Pt(22)
D.styles['Heading 1'].font.size=Pt(15);D.styles['Heading 1'].paragraph_format.space_before=Pt(10)
D.styles['Heading 2'].font.size=Pt(12)
D.styles['Caption'].font.size=Pt(9)
def p(t):D.add_paragraph(t)
def h(t):D.add_heading(t,level=1)
def table(headers,rows,widths):
 t=D.add_table(rows=1,cols=len(headers));t.autofit=False
 for c,w in zip(t.columns,widths):c.width=Inches(w)
 for i,x in enumerate(headers):t.rows[0].cells[i].text=x
 for row in rows:
  cells=t.add_row().cells
  for c,x in zip(cells,row):c.text=str(x)
 for ir,row in enumerate(t.rows):
  trPr=row._tr.get_or_add_trPr();dont=OxmlElement('w:cantSplit');trPr.append(dont)
  for ic,c in enumerate(row.cells):
   c.width=Inches(widths[ic]);pr=c._tc.get_or_add_tcPr();b=OxmlElement('w:tcBorders')
   for edge in ['top','left','bottom','right']:
    e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');b.append(e)
   pr.append(b)
   if ir==0:
    fill=OxmlElement('w:shd');fill.set(qn('w:fill'),'E8EEF2');pr.append(fill)
   for para in c.paragraphs:
    para.paragraph_format.space_before=Pt(4);para.paragraph_format.space_after=Pt(4)
    for run in para.runs:run.font.size=Pt(9.5);run.bold=ir==0
 D.add_paragraph().paragraph_format.space_after=Pt(0)
def image(name,width,caption):
 D.add_picture(str(P/'outputs'/name),width=Inches(width));D.add_paragraph(caption,'Caption')
def page():D.add_page_break()
D.add_paragraph('Coral Bleaching and Ocean Heat Stress\nin the Florida Keys','Title')
D.add_paragraph('Preliminary report | SDS 4135 | Bella | November 17, 2026','Subtitle')
h('Introduction')
p('This project examines how ocean heat stress, reef depth, geographic region, and year are associated with observed coral bleaching in the Florida Keys. The preliminary analysis combines field observations from 2005 through 2026 with satellite measurements. Higher heat stress appears associated with greater bleaching, although substantial variation remains. These exploratory patterns motivate multivariable modeling; they do not establish causation or demonstrate predictive accuracy.')
p('Coral bleaching involves the loss of the symbiotic algae or their pigments that give living coral much of its color. Prolonged unusually warm conditions can contribute to bleaching. Satellite temperature products describe the surrounding thermal environment, while field surveys record the response of actual coral colonies. Both are needed to examine how environmental exposure relates to observed bleaching [1].')
p('The main research question is: How well do accumulated heat stress, depth, region, and other available environmental conditions predict the proportion of surveyed coral colonies that are partially or fully bleached? Later work will compare multiple linear regression for survey bleaching prevalence with logistic regression for bleaching occurrence, followed by an animation comparing observations and predictions.')
h('Data Sources and Study Area')
p('Field records were obtained directly from the Florida Fish and Wildlife Conservation Commission Fish and Wildlife Research Institute through the FRRP and DRM download portal. Only transects 1 and 2 were used, because these record adult colonies across coral species; transects 3 and 4 target a selected group of disease susceptible species and would change the sampling population [2, 3].')
table(['Source','Coverage used','Role'],[
 ['FRRP and DRM field surveys','2005–2026','Observed condition, depth and location'],
 ['NOAA DHW','1998–November 16, 2026','Accumulated heat stress'],
 ['NOAA CoralTemp SST','1998–November 16, 2026','Daily surface temperature']], [2.2,2.2,2.5])
p('The study includes Upper, Middle, and Lower Keys and the Mid-Upper Keys Transition. The transition area was combined with Upper Keys for analysis because it was separated from that region in 2017. NOAA data cover approximately 24–26°N and 83.5–80°W at a native 0.05 degree grid, approximately 5 km. The earlier satellite years provide historical context; observed-versus-predicted comparisons begin with the field surveys in 2005.')
page();h('Data Cleaning and Outcome Definition')
p('The original downloads were preserved. A reproducible Python script standardized historical and recent column names, trimmed whitespace, parsed dates using their source formats, and verified that survey dates agreed with event years. Identifiers remained strings. Source, event, site, and survey date together define a unique site survey; a reused site number is not assumed to identify a permanent location across years.')
p('The selected geographic subset contains 180,214 colony records representing 2,871 site surveys. Individual colony rows were aggregated to each site survey while preserving the numbers of colonies examined and affected. Identical recorded colony attributes were retained because separate colonies can share the same species, size, and condition; the files do not provide unique biological colony identifiers.')
p('The historical FRRP protocol defines a blank bleaching entry as no bleaching. These blanks were standardized to N, matching the explicit normal-color code in the newer system. P denotes pale tissue, PB partial bleaching, and BL full bleaching [3, 4]. The primary binary outcome classifies PB and BL as bleached and N and P as not strictly bleached. An alternative outcome includes paling so the influence of this definition can be examined.')
p('The primary survey outcome is bleaching prevalence:')
p('Bleaching prevalence (%) = 100 × (partially bleached + fully bleached colonies) / eligible surveyed colonies.')
p('This measures the percentage of surveyed colonies affected, not the percentage of tissue bleached. No numerical tissue percentage was assigned to partially bleached colonies. The 306 colonies estimated to have no living tissue, based on combined old and recent mortality of 100%, were retained in the colony file but excluded from bleaching denominators. No unknown bleaching codes were found.')
p('Depth was converted from feet to meters by multiplying by 0.3048. Survey depth was calculated by taking the median depth within each represented transect and then averaging across transects. Two surveys had inconsistent depth values within a transect and were flagged. Earlier depth exports use the maximum of two measurements, whereas collection changed to one measurement in 2018; this difference remains a limitation [3].')
h('Matching Satellite Locations and Dates')
p('NOAA Degree Heating Weeks (DHW) describes accumulated thermal stress over the preceding 12 weeks, in degree Celsius weeks [1]. Survey locations were matched to the nearest eligible ocean pixel, using a fixed ocean availability mask and a maximum distance of 7.5 km. Longitudes and latitude ordering were standardized across the satellite products. The largest accepted distance was 4.72 km.')
p('Survey records contain dates but no dive times. Therefore, the primary modeling features use the exact previous calendar date, rather than same-day measurements that might include conditions after a dive. For example, an October 29 survey uses October 28 conditions. This is a retrospective date match, not proof of real-time product availability. Same-day values were retained separately for descriptive comparisons.')
p('Repeated NOAA timestamps at annual file boundaries were removed only after their pixel values were verified to agree. Missing source dates were not interpolated or treated as zero heat stress. A 28-day SST average requires all 28 days through the day before the survey. Six surveys had coordinates outside the downloaded box and were retained with flags rather than moved or imputed.')
page();h('Exploratory Data Analysis')
p('The usable merged dataset contains 2,865 surveys and 179,524 eligible colony records, covering August 18, 2005 through October 29, 2026. Every included survey has finite SST and DHW on the exact previous calendar date. The survey counts are 1,203 for Lower Keys, 553 for Middle Keys, and 1,109 for Upper Keys. The statistics below give each site survey equal weight.')
table(['Variable','Mean','Median','Q1','Q3','Range'],[
 ['Bleaching prevalence (%)','16.35','7.58','1.18','21.05','0–100'],
 ['Previous-day DHW (°C-weeks)','5.69','4.26','1.93','7.88','0–20.69'],
 ['Survey depth (m)','6.99','6.40','4.42','8.84','1.20–19.81'],
 ['Prior 28-day mean SST (°C)','30.27','30.31','29.84','30.78','27.34–32.08']], [2.55,.65,.65,.6,.6,1.25])
image('distributions.png',6.8,'Figure 1  Distributions of survey bleaching prevalence, previous-day DHW, and survey depth for the 2,865 matched surveys.')
p('Bleaching prevalence is strongly right-skewed: the mean exceeds the median, and most surveys have low values while a smaller number reach high prevalence. There are 654 zero-bleaching surveys, approximately 22.8% of the dataset. DHW is also right-skewed, with many low exposures and a tail toward high accumulated stress. Depth observations are concentrated at relatively shallow sites, with fewer deep surveys.')
p('These shapes do not by themselves violate multiple linear regression assumptions. After fitting, residual patterns, heteroskedasticity, influential observations, and predictions outside the 0–100% range will need assessment. The histograms alone are not a reason to delete uncommon values or transform the outcome automatically.')
h('Coverage and Completeness')
p('The four main numerical variables in the table have no missing values among the 2,865 included surveys. An optional 84-day maximum DHW feature is missing for 19 surveys because some source dates are unavailable; those surveys still have the primary previous-day DHW measurement. Survey coverage is uneven across regions and years, and Upper Keys has no observations in the 2017 model-ready subset. Empty region-year cells must not be displayed as zero bleaching.')
page();h('Relationships Among Variables')
image('bleaching_vs_dhw.png',6.6,'Figure 2  Observed bleaching prevalence versus previous-day DHW, colored by region. Each point is one site survey; overlapping points can obscure observations.')
p('Higher DHW is associated with higher bleaching prevalence in the pooled sample, but the scatter is wide. Some surveys have high bleaching at modest DHW, while others have little bleaching despite high DHW. The regions overlap considerably. This plot does not isolate regional effects or show that the relationship is linear after accounting for other predictors.')
table(['Pair of numerical predictors','Pearson correlation'],[
 ['DHW and prior 28-day mean SST','0.64'],['DHW and year','0.62'],['Mean SST and year','0.43'],
 ['Depth and DHW','−0.07'],['Depth and mean SST','−0.07'],['Depth and year','0.00']], [4.65,2.25])
p('The correlations indicate overlapping information among thermal conditions and year in this survey sample. They do not prove that warming caused the observed bleaching patterns or justify deleting a predictor by themselves. Variance inflation factors and model diagnostics will be assessed during modeling. Categorical region is not included in this numerical correlation table.')
page();h('Limitations and Next Steps')
p('The observations are surveys of selected colonies and sites rather than a complete census. Region-year sample sizes and species composition differ, so pooled summaries are not estimates of the percentage of all Florida Keys corals bleached. Nearby sites can share a satellite pixel, and colonies are clustered within surveys; uncertainty and validation should account for these dependencies. Satellite surface temperature may also differ from conditions experienced at reef depth.')
p('The 2025 database transition, the 2018 depth measurement change, two depth inconsistencies, and six coordinate anomalies remain documented. Neither satellite stress nor a future model prediction should be labeled as observed bleaching. The 2026 data are incomplete as of the download date, and the observed-versus-predicted animation will show only actual survey locations and dates where observations exist.')
p('The next stage will fit MLR for bleaching prevalence and a logistic model for colony bleaching, using colony-level outcomes with suitable clustering or grouped survey counts. Candidate predictors include DHW, depth, region, year, and recent mean SST. Backward elimination using AIC will be restricted to training observations and retain at least three distinct predictors. The bounded, skewed prevalence outcome and varying colony denominators will be considered when evaluating MLR.')
p('A chronological evaluation using 2005–2023 for development and 2024–2026 for testing has been proposed. Because the exploratory summaries and plots already include the full dataset, the later period is not completely untouched. Keeping it out of fitting and variable selection still provides a later-period assessment, but this exposure will be acknowledged. No model coefficients, significance tests, accuracy measures, or causal conclusions are reported at this preliminary stage.')
h('References')
refs=[
 '[1] NOAA Coral Reef Watch. Methodology and product description for Version 3.1 daily global 5 km satellite coral bleaching heat stress monitoring products. https://coralreefwatch.noaa.gov/product/5km/methodology.php',
 '[2] Florida Fish and Wildlife Conservation Commission Fish and Wildlife Research Institute. Disturbance Response Monitoring data download portal. https://coraldrm.org/DataDownload/DrmDataDownload',
 '[3] FWC-FWRI. FRRP Transects 1 and 2 metadata, updated May 2026; DRM database metadata, updated February 2026. Metadata PDFs downloaded with the survey exports and retained in the project documentation.',
 '[4] Florida Reef Resilience Program. Disturbance Response Monitoring 2020–2022 in-water protocol. https://ocean.floridamarine.org/FRRP/TrainingDocs/FRRP%20DRM%20In-Water%20Protocol%202021.pdf',
 'Satellite data: NOAA Pacific Islands OceanWatch ERDDAP, products CRW_dhw_v1_0 and CRW_sst_v3_1. Sources accessed November 17, 2026. Survey data courtesy of FWC-FWRI.'
]
for x in refs:
 a=D.add_paragraph(x);a.paragraph_format.space_after=Pt(7)
 for r in a.runs:r.font.size=Pt(9)
D.core_properties.author='Bella';D.core_properties.title='Coral Bleaching and Ocean Heat Stress in the Florida Keys';D.core_properties.subject='Preliminary report on introduction data cleaning and exploration'

for element in [D.styles.element, D.element]:
 for border in list(element.iter(qn('w:pBdr'))):
  border.getparent().remove(border)
out=P/'outputs/preliminary_report.docx';D.save(out);print(out)
