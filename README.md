# Bản lưu skill và plugin trên Claude

Lưu ngày 29/12/2026 từ các skill và plugin đang bật trên tài khoản Claude.

## Phân biệt

- **Skill**: một bộ hướng dẫn cho một loại việc (file `SKILL.md`, có thể kèm script, tài liệu). Thư mục `skills/` chứa các skill đứng riêng.
- **Plugin**: một gói có thể gồm nhiều skill, command, agent và kết nối MCP. Thư mục `plugins/`.

## Tổng quan

- Skill đứng riêng: 17 (chép nội dung 5, chỉ liệt kê 12)
- Plugin: 10, cung cấp 165 skill/command

## Skill tự tạo (`my-skills/`)

Nguồn: thư mục `TV_task/skills` trên máy `debian`.

| Skill | Công dụng |
|---|---|
| [screen-capture](my-skills/screen-capture) | Đưa cửa sổ ứng dụng hoặc tab trình duyệt ra trước, chụp màn hình, cắt phần cần lấy; mở ứng dụng theo yêu cầu (Linux, Windows) |

## A. Skill đứng riêng

### Đã lưu nội dung (Apache-2.0)

| Skill | Công dụng | Nguồn |
|---|---|---|
| [docx](skills/docx) | Tạo, đọc, sửa file Word | Anthropic (skill chính thức) |
| [pdf](skills/pdf) | Xử lý file PDF | Anthropic (skill chính thức) |
| [pptx](skills/pptx) | Tạo, đọc, sửa file PowerPoint | Anthropic (skill chính thức) |
| [xlsx](skills/xlsx) | Tạo, đọc, sửa bảng tính Excel/CSV | Anthropic (skill chính thức) |
| [skill-creator](skills/skill-creator) | Tạo, cải tiến và đánh giá skill | Anthropic (skill mẫu) |

### Chỉ liệt kê, không lưu nội dung

Repo này công khai. Các skill dưới đây hoặc có giấy phép cấm sao chép ra ngoài dịch vụ của Anthropic, hoặc không kèm giấy phép cho phép phân phối lại. Chúng vẫn dùng được trực tiếp trong Claude.

| Skill | Công dụng | Nguồn | Lý do |
|---|---|---|---|
| android-widget-builder | Làm widget cho Android | Anthropic (skill mẫu) | cấm sao chép |
| iphone-widget-builder | Làm widget cho iPhone/iPad | Anthropic (skill mẫu) | cấm sao chép |
| video-making | Làm video mới | Anthropic (skill mẫu) | cấm sao chép |
| artifact-emulator | Xem thử artifact như người dùng thấy | Anthropic (skill mẫu) | cấm sao chép |
| computer-use | Điều khiển ứng dụng trên máy tính | Anthropic (skill mẫu) | cấm sao chép |
| chrome-browser | Dùng Claude in Chrome | Anthropic (skill mẫu) | cấm sao chép |
| built-in-browser | Dùng trình duyệt trong app desktop | Anthropic (skill mẫu) | cấm sao chép |
| docs | Tạo tài liệu Claude Docs | Anthropic (skill mẫu) | không kèm giấy phép |
| google-workspace | Tạo, sửa file Google Drive/Docs/Sheets/Slides | Anthropic (skill mẫu) | không kèm giấy phép |
| deep-research | Nghiên cứu nhiều nguồn, viết báo cáo | Anthropic (skill mẫu) | không kèm giấy phép |
| import-memory | Nhập memory từ trợ lý AI khác | Anthropic (skill mẫu) | không kèm giấy phép |
| morning | Bản tin buổi sáng | Anthropic (skill mẫu) | không kèm giấy phép |

## B. Plugin

Tất cả cài từ thư mục plugin của Anthropic (`anthropic-plugin-directory`). Cột Nguồn là repo GitHub của tác giả. Nội dung lưu là bản đang cài trên tài khoản, có thể khác bản mới nhất trên GitHub.

| Plugin | Phiên bản | Tác giả | Skill | Command | Agent | MCP | Nguồn | Giấy phép |
|---|---|---|---|---|---|---|---|---|
| [headcount-operations](plugins/headcount-operations) | 1.1.0 | Chris Brock | 44 | 0 | 0 | 0 | [link](https://github.com/cbrock84/headcount) | MIT |
| [headcount-go-to-market](plugins/headcount-go-to-market) | 1.1.0 | Chris Brock | 48 | 0 | 0 | 0 | [link](https://github.com/cbrock84/headcount) | MIT |
| [small-business](plugins/small-business) | 1.35.4 | Anthropic | 44 | 0 | 0 | 35 | [link](https://github.com/anthropics/knowledge-work-plugins/tree/main/small-business) | Apache-2.0 |
| [marketing](plugins/marketing) | 1.2.0 | Anthropic | 8 | 0 | 0 | 13 | [link](https://github.com/anthropics/knowledge-work-plugins/tree/main/marketing) | Apache-2.0 |
| [engineering](plugins/engineering) | 1.2.1 | Anthropic | 10 | 0 | 0 | 10 | [link](https://github.com/anthropics/knowledge-work-plugins/tree/main/engineering) | Apache-2.0 |
| [frontend-design](plugins/frontend-design) | 1.1.1 | Anthropic | 1 | 0 | 0 | 0 | [link](https://github.com/anthropics/claude-plugins-official/tree/main/plugins/frontend-design) | Apache-2.0 |
| [code-review](plugins/code-review) | 1.0.1 | Anthropic | 0 | 1 | 0 | 0 | [link](https://github.com/anthropics/claude-plugins-official/tree/main/plugins/code-review) | Apache-2.0 |
| [feature-dev](plugins/feature-dev) | 1.0.1 | Anthropic | 0 | 1 | 3 | 0 | [link](https://github.com/anthropics/claude-plugins-official/tree/main/plugins/feature-dev) | Apache-2.0 |
| [gitlab](plugins/gitlab) | - | GitLab | 0 | 0 | 0 | 1 | [link](https://github.com/anthropics/claude-plugins-official/tree/main/external_plugins/gitlab) | Apache-2.0 (theo repo) |
| [text-to-cad](plugins/text-to-cad) | 0.11.21 | earthtojake | 8 | 0 | 0 | 0 | [link](https://github.com/earthtojake/text-to-cad) | MIT |

## C. Chi tiết từng plugin

### headcount-operations

44 Headcount skills for finance, operations, people, and data and analytics.

Nguồn: https://github.com/cbrock84/headcount


| Skill | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [ai-ml-governance](plugins/headcount-operations/skills/ai-ml-governance/SKILL.md) | Governs models and AI systems in production — intended use, evaluation, monitoring, human oversight, documentation, and the decision to deploy or… |
| [benefits-and-leave](plugins/headcount-operations/skills/benefits-and-leave/SKILL.md) | Designs and runs employee benefits and leave — health and retirement plans, leave policy, cost and renewal, and the administration that keeps them… |
| [budgeting-and-forecasting](plugins/headcount-operations/skills/budgeting-and-forecasting/SKILL.md) | Runs the planning cycle — annual budget, rolling forecast, consolidation of business unit inputs, and the variance analysis that explains actuals… |
| [business-continuity-and-resilience](plugins/headcount-operations/skills/business-continuity-and-resilience/SKILL.md) | Plans for operating through disruption — impact analysis, recovery objectives, continuity plans, and the exercises that prove they work. |
| [business-intelligence](plugins/headcount-operations/skills/business-intelligence/SKILL.md) | Builds reporting and self-serve analytics that people actually use — metric trees, dashboard design, distribution, and the discipline that stops… |
| [capacity-and-demand-planning](plugins/headcount-operations/skills/capacity-and-demand-planning/SKILL.md) | Matches operational capacity to expected demand — forecasting load, sizing teams and systems, managing queues, and deciding when to add capacity. |
| [capital-allocation](plugins/headcount-operations/skills/capital-allocation/SKILL.md) | Evaluates where to spend limited capital — investment appraisal, hurdle rates, payback, and comparing proposals that are not alike. |
| [capital-structure-and-covenants](plugins/headcount-operations/skills/capital-structure-and-covenants/SKILL.md) | Decides how the business is financed and what that financing then requires of it — debt versus equity, weighted average cost of capital as a hurdle… |
| [chief-data-officer](plugins/headcount-operations/skills/chief-data-officer/SKILL.md) | Owns data as an asset — governance, quality, the warehouse and semantic layer, analytics capability, and the governance of models built on top. |
| [chief-financial-officer](plugins/headcount-operations/skills/chief-financial-officer/SKILL.md) | Owns the financial position, covering planning, budgeting, forecasting, unit economics, cash, and the numbers the business is run and reported on. |
| [chief-human-resources-officer](plugins/headcount-operations/skills/chief-human-resources-officer/SKILL.md) | Owns the organization itself, covering org design, hiring, performance, compensation, development, culture, and employee relations. |
| [chief-operating-officer](plugins/headcount-operations/skills/chief-operating-officer/SKILL.md) | Owns execution, meaning how work actually gets done across the organization, including process, program management, capacity, vendors, supply chain,… |
| [compensation-and-leveling](plugins/headcount-operations/skills/compensation-and-leveling/SKILL.md) | Builds and maintains the leveling framework and pay structure — level definitions, salary bands, benchmarking, pay equity, and how raises and… |
| [cost-accounting](plugins/headcount-operations/skills/cost-accounting/SKILL.md) | Establishes what something actually costs — fixed, variable and mixed cost behavior, absorption versus variable costing, job-order, process and… |
| [data-engineering](plugins/headcount-operations/skills/data-engineering/SKILL.md) | Builds and operates data pipelines — ingestion, transformation, orchestration, quality testing, and reliability of data delivery. |
| [data-governance](plugins/headcount-operations/skills/data-governance/SKILL.md) | Establishes ownership, definitions, quality, access, and lineage for the organization's data. |
| [data-modeling](plugins/headcount-operations/skills/data-modeling/SKILL.md) | Designs the warehouse and semantic layer — source-to-mart structure, dimensional modeling, grain, slowly changing dimensions, and the metric layer… |
| [employee-relations](plugins/headcount-operations/skills/employee-relations/SKILL.md) | Handles the difficult human situations — grievances, complaints, investigations, conflict, and separations conducted properly. |
| [employment-compliance](plugins/headcount-operations/skills/employment-compliance/SKILL.md) | Covers the employment rules that carry real penalties — exempt and non-exempt classification, overtime and hours, employee versus contractor status,… |
| [facilities-and-workplace](plugins/headcount-operations/skills/facilities-and-workplace/SKILL.md) | Runs the physical and hybrid workplace — space planning, leases, health and safety, office services, and the operational side of where people work. |
| [financial-modeling](plugins/headcount-operations/skills/financial-modeling/SKILL.md) | Builds and stress-tests financial models for forecasting, scenario planning, and decision support — revenue build, cost structure, driver logic, and… |
| [financial-reporting-and-close](plugins/headcount-operations/skills/financial-reporting-and-close/SKILL.md) | Runs the period-end close and produces reporting — close calendar, reconciliations, accruals, variance analysis, and reporting that gets read. |
| [financial-statement-analysis](plugins/headcount-operations/skills/financial-statement-analysis/SKILL.md) | Reads a set of financial statements and establishes what changed and why — fluctuation analysis against prior period and against budget,… |
| [hiring-and-interviewing](plugins/headcount-operations/skills/hiring-and-interviewing/SKILL.md) | Designs and runs hiring — role definition, sourcing, interview loop design, structured evaluation, and the decision itself. |
| [incident-management](plugins/headcount-operations/skills/incident-management/SKILL.md) | Runs an operational incident from detection to closed action — declaring it and naming a commander, separating the people restoring service from the… |
| [internal-controls-and-audit](plugins/headcount-operations/skills/internal-controls-and-audit/SKILL.md) | Designs and tests controls over financial reporting — segregation of duties, approval limits, evidence, and preparing for audit. |
| [learning-and-development](plugins/headcount-operations/skills/learning-and-development/SKILL.md) | Builds capability — skills gaps, career frameworks, training that transfers to the job, and internal mobility. |
| [onboarding-and-offboarding](plugins/headcount-operations/skills/onboarding-and-offboarding/SKILL.md) | Designs the joining and leaving experience — first-day readiness, ramp to productivity, knowledge capture, and clean exits. |
| [operating-cadence](plugins/headcount-operations/skills/operating-cadence/SKILL.md) | Designs the rhythm an organization runs on — which reviews happen weekly, monthly and quarterly, what each one decides, who owns the numbers… |
| [org-design](plugins/headcount-operations/skills/org-design/SKILL.md) | Designs how an organization is structured — reporting lines, team boundaries, spans and layers, role definition, and workforce planning against the… |
| [payroll-operations](plugins/headcount-operations/skills/payroll-operations/SKILL.md) | Runs the pay cycle so it is right, on time, and provable — the calendar and cutoffs, what feeds pay from the HRIS and time systems, gross-to-net and… |
| [performance-management](plugins/headcount-operations/skills/performance-management/SKILL.md) | Runs performance systems that change behavior — expectations, feedback, review cycles, calibration, and handling underperformance. |
| [process-design](plugins/headcount-operations/skills/process-design/SKILL.md) | Designs, documents, and fixes operational processes — mapping the current state, finding where work actually stalls, redesigning the flow, and… |
| [procurement-and-sourcing](plugins/headcount-operations/skills/procurement-and-sourcing/SKILL.md) | Buys well — specifying need, running competitive sourcing, negotiating, and category strategy before a contract exists. |
| [quality-management](plugins/headcount-operations/skills/quality-management/SKILL.md) | Builds quality into operations — defining standards, catching defects at the right point, root cause analysis, and continuous improvement. |
| [quantitative-analysis](plugins/headcount-operations/skills/quantitative-analysis/SKILL.md) | Answers a business question with data without fooling yourself — framing the question so an answer would change something, choosing the right… |
| [revenue-recognition](plugins/headcount-operations/skills/revenue-recognition/SKILL.md) | Determines when and how revenue is recognized — performance obligations, contract terms that change the answer, and the deal structures that create… |
| [service-level-management](plugins/headcount-operations/skills/service-level-management/SKILL.md) | Defines and manages service levels — setting targets that reflect what customers need, measuring honestly, and handling breaches. |
| [supply-chain-and-logistics](plugins/headcount-operations/skills/supply-chain-and-logistics/SKILL.md) | Manages the flow of goods and inputs — sourcing, inventory, lead times, fulfillment, and supply risk. |
| [tax](plugins/headcount-operations/skills/tax/SKILL.md) | Structures the tax questions a growing business faces — corporate income, sales and use, payroll, nexus, and the obligations created by hiring or… |
| [treasury-and-liquidity](plugins/headcount-operations/skills/treasury-and-liquidity/SKILL.md) | Manages cash and liquidity — cash forecasting, runway, working capital, banking structure, and currency and counterparty exposure. |
| [unit-economics](plugins/headcount-operations/skills/unit-economics/SKILL.md) | Establishes whether the business makes money on each customer or unit — contribution margin, acquisition cost, payback period, lifetime value, and… |
| [vendor-management](plugins/headcount-operations/skills/vendor-management/SKILL.md) | Selects, contracts, and manages suppliers and vendors — requirements, evaluation, negotiation support, onboarding, performance management, and exit. |
| [workforce-planning](plugins/headcount-operations/skills/workforce-planning/SKILL.md) | Plans the shape and size of the workforce — demand for roles, build-versus-buy, attrition, and sequencing hiring against budget. |

### headcount-go-to-market

48 Headcount skills for marketing, demand generation, revenue, and customer experience.

Nguồn: https://github.com/cbrock84/headcount


| Skill | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [account-based-marketing](plugins/headcount-go-to-market/skills/account-based-marketing/SKILL.md) | Concentrates marketing and sales effort on a named set of accounts rather than on volume — qualifying whether the model fits your economics at all,… |
| [activation](plugins/headcount-go-to-market/skills/activation/SKILL.md) | Gets new users from signup to first real value — signup flow, onboarding, time-to-value, and the early experience that determines whether someone… |
| [ai-search-optimization](plugins/headcount-go-to-market/skills/ai-search-optimization/SKILL.md) | Optimizes for AI assistants and AI-generated answers — being retrievable, being cited, and being represented accurately when a model answers on your… |
| [app-store-optimization](plugins/headcount-go-to-market/skills/app-store-optimization/SKILL.md) | Improves visibility and conversion in the App Store and Google Play — metadata, keywords, screenshots, ratings, and the listing experience that turns… |
| [behavioral-marketing](plugins/headcount-go-to-market/skills/behavioral-marketing/SKILL.md) | Applies decision science and cognitive bias research to marketing and product decisions — how people actually choose under uncertainty, and how… |
| [brand-voice](plugins/headcount-go-to-market/skills/brand-voice/SKILL.md) | Captures how a person or brand actually writes and turns it into reusable voice instructions every other content skill draws from. |
| [chief-content-officer](plugins/headcount-go-to-market/skills/chief-content-officer/SKILL.md) | Runs content as an operation — the production pipeline, editorial calendar, repurposing engine, competitive content intelligence, and audits of what… |
| [chief-customer-officer](plugins/headcount-go-to-market/skills/chief-customer-officer/SKILL.md) | Owns the customer's experience after the sale — support, success, escalation, and the feedback loop back into product. |
| [chief-marketing-officer](plugins/headcount-go-to-market/skills/chief-marketing-officer/SKILL.md) | Owns brand, demand generation, content, communications, and how the market understands what the business does. |
| [chief-revenue-officer](plugins/headcount-go-to-market/skills/chief-revenue-officer/SKILL.md) | Owns the revenue engine end to end, covering sales, monetization, pricing, customer success, retention, and partnerships. |
| [content-strategy](plugins/headcount-go-to-market/skills/content-strategy/SKILL.md) | Decides what content to make and why — topic territory, format mix, cadence, and how content connects to a business outcome rather than to traffic. |
| [customer-onboarding-and-implementation](plugins/headcount-go-to-market/skills/customer-onboarding-and-implementation/SKILL.md) | Takes a new customer from signature to working — setting a definition of live that both sides agreed before the contract was signed, planning and… |
| [customer-research](plugins/headcount-go-to-market/skills/customer-research/SKILL.md) | Plans, runs, and synthesizes customer research — interviews, surveys, win-loss analysis, and message testing — into findings that change decisions. |
| [customer-success-management](plugins/headcount-go-to-market/skills/customer-success-management/SKILL.md) | Runs the ongoing relationship with accounts after the sale — segmenting coverage against account value, building a health score that predicts rather… |
| [deal-negotiation](plugins/headcount-go-to-market/skills/deal-negotiation/SKILL.md) | Negotiates a commercial deal without giving away the terms that matter — preparing your walk-away and theirs, trading concessions rather than… |
| [escalation-management](plugins/headcount-go-to-market/skills/escalation-management/SKILL.md) | Handles customer situations that have exceeded normal support — severity assessment, incident communication, executive escalation, and recovering a… |
| [events-and-field-marketing](plugins/headcount-go-to-market/skills/events-and-field-marketing/SKILL.md) | Plans and runs events that produce pipeline — conferences, trade shows, webinars, field programs, and measuring whether any of it worked. |
| [experimentation](plugins/headcount-go-to-market/skills/experimentation/SKILL.md) | Designs, runs, and reads A/B tests and growth experiments — hypothesis, sample size, duration, and honest interpretation. |
| [landing-page-cro-expert](plugins/headcount-go-to-market/skills/landing-page-cro-expert/SKILL.md) | Audits and rewrites landing pages, homepages, and sales pages to increase conversion — diagnosing why a page is not converting, rewriting headlines,… |
| [lead-capture](plugins/headcount-go-to-market/skills/lead-capture/SKILL.md) | Converts anonymous traffic into known contacts — lead magnets, gated content, free tools, popups, and the forms behind them. |
| [lifecycle-messaging](plugins/headcount-go-to-market/skills/lifecycle-messaging/SKILL.md) | Designs automated email and SMS programs — welcome and onboarding sequences, nurture, re-engagement, transactional messaging, and the timing and… |
| [listing-distribution](plugins/headcount-go-to-market/skills/listing-distribution/SKILL.md) | Gets a product listed where buyers and crawlers look — directories, marketplaces, review sites, comparison pages, and aggregators. |
| [marketing-analytics](plugins/headcount-go-to-market/skills/marketing-analytics/SKILL.md) | Sets up, audits, and reports on marketing measurement — tracking plans, event schemas, attribution models, and the dashboards built on them. |
| [marketing-campaign-planner](plugins/headcount-go-to-market/skills/marketing-campaign-planner/SKILL.md) | Designs a coordinated multi-channel campaign or product launch around one story — objective, message, channel sequencing, timeline, assets, and the… |
| [marketing-copywriting](plugins/headcount-go-to-market/skills/marketing-copywriting/SKILL.md) | Writes and edits marketing copy for any surface — homepage, product and pricing pages, ads, emails, and collateral — and sharpens existing copy that… |
| [marketing-planning](plugins/headcount-go-to-market/skills/marketing-planning/SKILL.md) | Builds the marketing plan of record — objectives, channel mix, budget allocation, sequencing, and the measurement that says whether it worked. |
| [newsletter-writer](plugins/headcount-go-to-market/skills/newsletter-writer/SKILL.md) | Writes and edits newsletters and marketing emails people actually open — subject lines, opening, structure, voice, and the conversion turn where… |
| [outbound-prospecting](plugins/headcount-go-to-market/skills/outbound-prospecting/SKILL.md) | Finds, qualifies, and reaches prospects through cold outreach — list building, qualification criteria, cold email and multi-channel sequences, and… |
| [paid-advertising](plugins/headcount-go-to-market/skills/paid-advertising/SKILL.md) | Plans, runs, and optimizes paid acquisition across search, social, and display — account structure, targeting, creative, bidding, budget, and the… |
| [partnership-marketing](plugins/headcount-go-to-market/skills/partnership-marketing/SKILL.md) | Builds reach through other people's audiences — co-marketing partnerships, creator and influencer programs, and community building. |
| [positioning-and-messaging](plugins/headcount-go-to-market/skills/positioning-and-messaging/SKILL.md) | Establishes what a product is understood to be, for whom, and instead of what — then turns that into the messaging every other surface inherits. |
| [pricing-and-packaging](plugins/headcount-go-to-market/skills/pricing-and-packaging/SKILL.md) | Sets price, structures packages and tiers, and designs the monetization surfaces that carry them — upgrade paths, paywalls, and offer construction. |
| [product-launch](plugins/headcount-go-to-market/skills/product-launch/SKILL.md) | Takes something built and gets it into the market — tiering the launch to match what it actually warrants, sequencing internal readiness before… |
| [programmatic-seo](plugins/headcount-go-to-market/skills/programmatic-seo/SKILL.md) | Builds large sets of search-targeted pages from a template and a dataset — the location, comparison, integration, and use-case pages that capture… |
| [public-relations](plugins/headcount-go-to-market/skills/public-relations/SKILL.md) | Plans and executes earned media — press strategy, journalist outreach, announcements, commentary, and crisis response. |
| [referral-programs](plugins/headcount-go-to-market/skills/referral-programs/SKILL.md) | Designs and improves referral, affiliate, and word-of-mouth programs — incentive structure, mechanics, timing, and fraud control. |
| [retention](plugins/headcount-go-to-market/skills/retention/SKILL.md) | Diagnoses and reduces churn — cancellation flows, save offers, failed-payment recovery, at-risk detection, and the product and service causes… |
| [revenue-operations](plugins/headcount-go-to-market/skills/revenue-operations/SKILL.md) | Runs the mechanics of the revenue engine — lead lifecycle definitions, routing, CRM hygiene, forecasting process, pipeline reporting, and the… |
| [sales-compensation-and-territory](plugins/headcount-go-to-market/skills/sales-compensation-and-territory/SKILL.md) | Designs quotas, territories and commission plans that produce the behavior the business needs — sizing territories against real potential, setting… |
| [sales-enablement](plugins/headcount-go-to-market/skills/sales-enablement/SKILL.md) | Builds what a sales team needs to sell — pitch decks, one-pagers, objection handling, competitive battlecards, demo scripts, and case studies. |
| [self-service-and-knowledge](plugins/headcount-go-to-market/skills/self-service-and-knowledge/SKILL.md) | Builds the help center, in-product guidance, and knowledge base that let customers resolve problems without contacting anyone — content, findability,… |
| [seo-strategy](plugins/headcount-go-to-market/skills/seo-strategy/SKILL.md) | Audits and improves organic search performance — technical health, site architecture, internal linking, structured data, and the content decisions… |
| [social-post-craft](plugins/headcount-go-to-market/skills/social-post-craft/SKILL.md) | Writes, structures, and evaluates social posts end to end — hooks, body, formatting for how each platform renders, and a quality check before… |
| [support-operations](plugins/headcount-go-to-market/skills/support-operations/SKILL.md) | Designs and runs the support function — channels, queues, routing, staffing, service levels, quality, and the metrics that show whether it is working. |
| [video-content](plugins/headcount-go-to-market/skills/video-content/SKILL.md) | Plans and scripts short-form and long-form video, and designs the packaging — titles, thumbnails, and openings — that determines whether it gets… |
| [visual-content](plugins/headcount-go-to-market/skills/visual-content/SKILL.md) | Designs and directs the visual assets that carry content — carousels, infographics, quote graphics, diagrams, and social imagery — including the… |
| [voice-of-customer](plugins/headcount-go-to-market/skills/voice-of-customer/SKILL.md) | Builds the loop from what customers say to what gets changed — collecting feedback, distinguishing signal from noise, routing it to owners, and… |
| [youtube-producer](plugins/headcount-go-to-market/skills/youtube-producer/SKILL.md) | Plans, packages, and scripts long-form video for retention and channel growth — idea selection, titles and thumbnails, script structure, and… |

### small-business

Pre-built small business workflows to help you run and grow your business. Supports a majority of the tools you already use. You approve every step that touches money or customers. Install and then ask Claude to help you get onboarded.

Nguồn: https://github.com/anthropics/knowledge-work-plugins/tree/main/small-business


| Skill | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [ad-manager](plugins/small-business/skills/ad-manager/SKILL.md) | The ads consultant that becomes an ads agent. |
| [ap-processor](plugins/small-business/skills/ap-processor/SKILL.md) | Works the bill pile end to end: reads bills and vendor statements out of the AP inbox or from uploaded PDFs and phone photos, pulls out vendor,… |
| [brand-style](plugins/small-business/skills/brand-style/SKILL.md) | Sets and updates the owner's brand look and output preferences, which every page and document the plugin produces then follows automatically. |
| [build-agent](plugins/small-business/skills/build-agent/SKILL.md) | Turns a task the owner keeps doing by hand into a named, reusable skill they can trigger by name or put on a schedule. |
| [build-connector](plugins/small-business/skills/build-connector/SKILL.md) | Gets Claude talking to a tool nobody built an official connector for. |
| [business-pulse](plugins/small-business/skills/business-pulse/SKILL.md) | Produces a one-page cross-functional business snapshot for SMB owners — cash position (the ledger: MYOB, NetSuite, QuickBooks, Xero, or Zoho Books),… |
| [call-list](plugins/small-business/skills/call-list/SKILL.md) | Builds today's call list. |
| [canva-creator](plugins/small-business/skills/canva-creator/SKILL.md) | Takes an approved content brief and executes a campaign end-to-end: builds the posting calendar, generates Canva designs for social posts, drafts… |
| [cash-flow-snapshot](plugins/small-business/skills/cash-flow-snapshot/SKILL.md) | Reads AR/AP, historical cash timing, and known fixed costs from the ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books) or from PayPal, Square,… |
| [close-month](plugins/small-business/skills/close-month/SKILL.md) | Closes the books and turns them into a decision as a three-link chain — month-end-prep reconciles the ledger against every connected payment… |
| [content-strategy](plugins/small-business/skills/content-strategy/SKILL.md) | Analyzes sales data from PayPal and QuickBooks to find top performers and slow movers, layers in seasonality, and produces a prioritized 30-day… |
| [contract-review](plugins/small-business/skills/contract-review/SKILL.md) | Lightweight NDA, MSA, and vendor contract review for SMBs without legal on staff. |
| [crm-autopilot](plugins/small-business/skills/crm-autopilot/SKILL.md) | Keeps the CRM current without the owner ever opening it. |
| [grant-rfp-writer](plugins/small-business/skills/grant-rfp-writer/SKILL.md) | Finds grant and solicitation opportunities the organization actually qualifies for, runs a hard go/no-go before anyone starts writing, drafts the… |
| [grow-pipeline](plugins/small-business/skills/grow-pipeline/SKILL.md) | Fills the funnel end to end without the owner babysitting it — reads the market and the competition for context, builds a ranked list of named… |
| [growth-pulse](plugins/small-business/skills/growth-pulse/SKILL.md) | Answers one question for an SMB owner — is the growth engine actually working? |
| [hiring-screener](plugins/small-business/skills/hiring-screener/SKILL.md) | Takes a pile of applications and turns it into a ranked shortlist, scored only against the job's stated rubric, with drafted replies to every… |
| [inbox-manager](plugins/small-business/skills/inbox-manager/SKILL.md) | Turns a full inbox into a short, ranked list of what actually needs the owner. |
| [inventory-planner](plugins/small-business/skills/inventory-planner/SKILL.md) | Works out what to reorder and when, from what is actually selling: pulls sales history and stock on hand from Shopify, Square, NetSuite, or an… |
| [invoice-chase](plugins/small-business/skills/invoice-chase/SKILL.md) | Drafts overdue-invoice reminder emails from the ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books) plus PayPal, Stripe, and Airwallex data,… |
| [job-post-builder](plugins/small-business/skills/job-post-builder/SKILL.md) | Builds end-to-end hiring packets — job post, structured interview guide with scoring rubric, and offer letter template — from a hiring brief. |
| [lead-finder](plugins/small-business/skills/lead-finder/SKILL.md) | Builds a ranked list of prospects worth contacting. |
| [lead-triage](plugins/small-business/skills/lead-triage/SKILL.md) | Scores inbound HubSpot leads by engagement signals, company fit, and urgency markers, ranks the ones worth a call today with talking points, drafts… |
| [marketing-monday](plugins/small-business/skills/marketing-monday/SKILL.md) | Delivers the weekly growth briefing as one merged read — whether the growth engine is working, what customers are saying in public and private, what… |
| [monday-brief](plugins/small-business/skills/monday-brief/SKILL.md) | Runs the owner's Monday morning briefing as a two-link chain — business-pulse for the cross-connector snapshot of cash, sales, and pipeline, and… |
| [month-end-prep](plugins/small-business/skills/month-end-prep/SKILL.md) | Reconciles the accounting ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books) against PayPal, Shopify, Square, and Stripe settlements, flags… |
| [outreach-composer](plugins/small-business/skills/outreach-composer/SKILL.md) | Writes prospect outreach and follow-up sequences that sound like the owner wrote them, not like an AI did. |
| [pay-the-bills](plugins/small-business/skills/pay-the-bills/SKILL.md) | Works the bill pile from the AP inbox all the way to a staged payment run — reads and codes every bill, then checks the cash position before a dollar… |
| [payroll-prep](plugins/small-business/skills/payroll-prep/SKILL.md) | Gets payroll ready to run without anyone getting shorted: pulls timesheets from Gusto, QuickBooks Payroll, or an uploaded spreadsheet, totals… |
| [plan-payroll](plugins/small-business/skills/plan-payroll/SKILL.md) | Runs the payroll-confidence chain end to end — forecasts cash across the payroll window with cash-flow-snapshot, ranks and drafts overdue-invoice… |
| [proposal-builder](plugins/small-business/skills/proposal-builder/SKILL.md) | Turns whatever came out of a discovery conversation — a call transcript, a voice memo, jobsite photos, an RFP document, a set of drawings, or scrappy… |
| [reactivate](plugins/small-business/skills/reactivate/SKILL.md) | Wins back customers who have quietly stopped buying — finds the ones whose gap has stretched past their own normal rhythm or who are showing churn… |
| [report-builder](plugins/small-business/skills/report-builder/SKILL.md) | Turns a plain-English description of a recurring report into a real, repeatable report — defines the metrics, pulls them from whatever data sources… |
| [report-pack](plugins/small-business/skills/report-pack/SKILL.md) | Delivers the owner's custom recurring report pack on a set cadence — runs the saved report definition from report-builder, wraps it in a… |
| [restock](plugins/small-business/skills/restock/SKILL.md) | Turns what is actually selling into a reorder decision and gets it all the way into the books — computes sales velocity and conservative stockout… |
| [review-reputation](plugins/small-business/skills/review-reputation/SKILL.md) | Watches what customers are saying in public and in private, then does something about it. |
| [seo-ai-visibility](plugins/small-business/skills/seo-ai-visibility/SKILL.md) | Audits and fixes both halves of being found — classic search and AI answers. |
| [smb-onboard](plugins/small-business/skills/smb-onboard/SKILL.md) | Claude as the trainer. |
| [smb-router](plugins/small-business/skills/smb-router/SKILL.md) | The front door to the Small Business plugin. |
| [social-content-engine](plugins/small-business/skills/social-content-engine/SKILL.md) | Runs the owner's content operation as a standing thing rather than a one-off: keeps a rolling posting calendar, learns the owner's voice, generates… |
| [speed-to-lead](plugins/small-business/skills/speed-to-lead/SKILL.md) | Makes sure no inbound lead goes unanswered. |
| [tax-prep](plugins/small-business/skills/tax-prep/SKILL.md) | Prepares tax materials as a two-link chain — month-end-prep confirms the books are closed and reconciled first, then tax-season-organizer calculates… |
| [tax-season-organizer](plugins/small-business/skills/tax-season-organizer/SKILL.md) | Prepares tax-season materials for the owner's accountant, not tax advice. |
| [ticket-deflector](plugins/small-business/skills/ticket-deflector/SKILL.md) | Reads a forwarded customer email or ticket, pulls order and refund status from a payments connector (PayPal, Square, or Stripe) or Shopify, account… |

Kết nối MCP khai báo: airwallex, apollo-io, atlassian, canva, clay, docusign, emergent, expensify, gmail, google-calendar, google-drive, gusto, hubspot, intuit-mailchimp, intuit-quickbooks, monday-com, myob, notion, paypal, ramp, ringex-chat, shopify, slack, square, stripe, tiktok, trello, wix, xero, zapier, zoho-books, zoho-crm, zoho-desk, zoho-projects, zoom

### marketing

Create content, plan campaigns, and analyze performance across marketing channels. Maintain brand voice consistency, track competitors, and report on what's working.

Nguồn: https://github.com/anthropics/knowledge-work-plugins/tree/main/marketing


| Skill | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [brand-review](plugins/marketing/skills/brand-review/SKILL.md) | Review content against your brand voice, style guide, and messaging pillars, flagging deviations by severity with specific before/after fixes. |
| [campaign-plan](plugins/marketing/skills/campaign-plan/SKILL.md) | Generate a full campaign brief with objectives, audience, messaging, channel strategy, content calendar, and success metrics. |
| [competitive-brief](plugins/marketing/skills/competitive-brief/SKILL.md) | Research competitors and generate a positioning and messaging comparison with content gaps, opportunities, and threats. |
| [content-creation](plugins/marketing/skills/content-creation/SKILL.md) | Draft marketing content across channels — blog posts, social media, email newsletters, landing pages, press releases, and case studies. |
| [draft-content](plugins/marketing/skills/draft-content/SKILL.md) | Draft blog posts, social media, email newsletters, landing pages, press releases, and case studies with channel-specific formatting and SEO… |
| [email-sequence](plugins/marketing/skills/email-sequence/SKILL.md) | Design and draft multi-email sequences with full copy, timing, branching logic, exit conditions, and performance benchmarks. |
| [performance-report](plugins/marketing/skills/performance-report/SKILL.md) | Build a marketing performance report with key metrics, trend analysis, wins and misses, and prioritized optimization recommendations. |
| [seo-audit](plugins/marketing/skills/seo-audit/SKILL.md) | Run a comprehensive SEO audit — keyword research, on-page analysis, content gaps, technical checks, and competitor comparison. |

Kết nối MCP khai báo: slack, canva, figma, hubspot, amplitude, amplitude-eu, notion, ahrefs, similarweb, klaviyo, supermetrics, google calendar, gmail

### engineering

Streamline engineering workflows — standups, code review, architecture decisions, incident response, and technical documentation. Works with your existing tools or standalone.

Nguồn: https://github.com/anthropics/knowledge-work-plugins/tree/main/engineering


| Skill | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [architecture](plugins/engineering/skills/architecture/SKILL.md) | Create or evaluate an architecture decision record (ADR). |
| [code-review](plugins/engineering/skills/code-review/SKILL.md) | Review code changes for security, performance, and correctness. |
| [debug](plugins/engineering/skills/debug/SKILL.md) | Structured debugging session — reproduce, isolate, diagnose, and fix. |
| [deploy-checklist](plugins/engineering/skills/deploy-checklist/SKILL.md) | Pre-deployment verification checklist. |
| [documentation](plugins/engineering/skills/documentation/SKILL.md) | Write and maintain technical documentation. |
| [incident-response](plugins/engineering/skills/incident-response/SKILL.md) | Run an incident response workflow — triage, communicate, and write postmortem. |
| [standup](plugins/engineering/skills/standup/SKILL.md) | Generate a standup update from recent activity. |
| [system-design](plugins/engineering/skills/system-design/SKILL.md) | Design systems, services, and architectures. |
| [tech-debt](plugins/engineering/skills/tech-debt/SKILL.md) | Identify, categorize, and prioritize technical debt. |
| [testing-strategy](plugins/engineering/skills/testing-strategy/SKILL.md) | Design test strategies and test plans. |

Kết nối MCP khai báo: slack, linear, asana, atlassian, notion, github, pagerduty, datadog, google calendar, gmail

### frontend-design

Frontend design skill for UI/UX implementation

Nguồn: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/frontend-design


| Skill | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [frontend-design](plugins/frontend-design/skills/frontend-design/SKILL.md) | Guidance for distinctive, intentional visual design when building new UI or reshaping an existing one. |

### code-review

Automated code review for pull requests using multiple specialized agents with confidence-based scoring

Nguồn: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/code-review


| Command | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [code-review](plugins/code-review/commands/code-review.md) | Code review a pull request |

### feature-dev

Comprehensive feature development workflow with specialized agents for codebase exploration, architecture design, and quality review

Nguồn: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/feature-dev


| Command | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [feature-dev](plugins/feature-dev/commands/feature-dev.md) | Guided feature development with codebase understanding and architecture focus |

| Agent | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [code-architect](plugins/feature-dev/agents/code-architect.md) | Designs feature architectures by analyzing existing codebase patterns and conventions, then providing comprehensive implementation blueprints with… |
| [code-explorer](plugins/feature-dev/agents/code-explorer.md) | Deeply analyzes existing codebase features by tracing execution paths, mapping architecture layers, understanding patterns and abstractions, and… |
| [code-reviewer](plugins/feature-dev/agents/code-reviewer.md) | Reviews code for bugs, logic errors, security vulnerabilities, code quality issues, and adherence to project conventions, using confidence-based… |

### gitlab

GitLab DevOps platform integration. Manage repositories, merge requests, CI/CD pipelines, issues, and wikis. Full access to GitLab's comprehensive DevOps lifecycle tools.

Nguồn: https://github.com/anthropics/claude-plugins-official/tree/main/external_plugins/gitlab


Kết nối MCP khai báo: gitlab

### text-to-cad

The text-to-cad plugin gives your agent local workflows for generating 3D models as STEP, GLB, STL or 3MF files. It also does design for manufacturing checks, generates engineering drawings, and connects to popular 3D printing, sheet metal and CNC fabrication services.

Nguồn: https://github.com/earthtojake/text-to-cad


| Skill | Mô tả (bản gốc tiếng Anh) |
|---|---|
| [cad](plugins/text-to-cad/skills/cad/SKILL.md) | Designs and edits 3D CAD - parametric parts, assemblies, mechanisms and 2D cut profiles, written as build123d Python and shown live in the… |
| [engineering-drawing](plugins/text-to-cad/skills/engineering-drawing/SKILL.md) | Makes an engineering drawing of a part as a PDF, projected from its 3D geometry so the drawing follows the model, with dimensioned orthographic… |
| [fea](plugins/text-to-cad/skills/fea/SKILL.md) | Checks whether a part, or an assembly of bonded parts, is strong enough under its loads, as a linear static stress study (FEA). |
| [pcb](plugins/text-to-cad/skills/pcb/SKILL.md) | Designs, edits and reviews KiCad circuit boards and schematics (.kicad_pcb, .kicad_sch). |
| [print3d](plugins/text-to-cad/skills/print3d/SKILL.md) | Gets a part 3D printed - slices an .stl, .3mf or .obj into G-code with OrcaSlicer and, for a Bambu Lab printer, hands it to Bambu's own app. |
| [render](plugins/text-to-cad/skills/render/SKILL.md) | Renders photoreal images and videos of a text-to-cad model, a STEP or an xbf with Blender - a hero shot, a product or README picture, a turntable,… |
| [robot-simulation](plugins/text-to-cad/skills/robot-simulation/SKILL.md) | Writes and reviews robot and world descriptions (URDF, SRDF, MJCF) for ROS, MoveIt and MuJoCo. |
| [sendcutsend](plugins/text-to-cad/skills/sendcutsend/SKILL.md) | Checks DXF and STEP files against SendCutSend.com's ordering guide, catalog and specs before an order. |

## Không nằm trong bản lưu

Các công cụ tích hợp sẵn của Claude (ví dụ dataviz, cowork-plugin, explain-usage, setup-claude, plugin-authoring) không xuất hiện trong danh sách skill của tài khoản nên không được lưu.
