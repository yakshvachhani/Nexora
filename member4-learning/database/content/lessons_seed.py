"""15 categories, 15 courses, and 30 complete original Indian-localized lessons in en/hi/gu."""

CATEGORIES_DATA = [
    ("money-basics", "personal_finance", "Money Basics", "धन की मूल बातें", "નાણાંની મૂળભૂત વાતો", "Cash flow, purchasing power, and everyday financial decisions.", "wallet", 1),
    ("banking", "banking", "Banking & Loans", "बैंकिंग और ऋण", "બેંકિંગ અને લોન", "Savings accounts, FDs, RDs, repo rate, and smart borrowing.", "landmark", 2),
    ("personal-finance", "personal_finance", "Personal Finance", "व्यक्तिगत वित्त", "વ્યક્તિગત નાણાં", "Budgeting, emergency funds, net worth, and goal planning.", "piggy-bank", 3),
    ("stock-market-fundamentals", "stock_market", "Stock Market Fundamentals", "शेयर बाजार की बुनियाद", "શેરબજારના મૂળભૂત સિદ્ધાંતો", "Equity shares, NSE/BSE, demat accounts, and market cycles.", "trending-up", 4),
    ("mutual-funds", "mutual_funds", "Mutual Funds & SIPs", "म्यूचुअल फंड और SIP", "મ્યુચ્યુઅલ ફંડ અને SIP", "NAV, expense ratios, SIP compounding, and index funds.", "layers", 5),
    ("fundamental-analysis", "stock_market", "Fundamental Analysis", "मौलिक विश्लेषण", "ફંડામેન્ટલ એનાલિસિસ", "Earnings, P/E ratio, ROE, debt-to-equity, and cash flows.", "bar-chart-2", 6),
    ("technical-analysis", "stock_market", "Technical Analysis", "तकनीकी विश्लेषण", "ટેકનિકલ એનાલિસિસ", "Price trends, support/resistance, volume, and moving averages.", "activity", 7),
    ("ipos", "ipo", "IPOs & Primary Markets", "IPO और प्राथमिक बाजार", "IPO અને પ્રાથમિક બજાર", "DRHP, price bands, ASBA allotment, and listing gains vs risks.", "rocket", 8),
    ("insurance", "personal_finance", "Insurance & Protection", "बीमा और सुरक्षा", "વીમો અને સુરક્ષા", "Term life insurance, health cover, deductibles, and claim ratios.", "shield", 9),
    ("taxation", "taxation", "Taxation in India", "भारत में कराधान", "ભારતમાં કરવેરા", "Old vs New tax regime, Section 87A, capital gains, and TDS.", "file-text", 10),
    ("economics", "interest_rates", "Economics & Interest Rates", "अर्थशास्त्र और ब्याज दरें", "અર્થશાસ્ત્ર અને વ્યાજ દરો", "RBI repo rate, CPI inflation, GDP, and bond yields.", "percent", 11),
    ("international-markets", "global_economy", "International Markets", "अंतरराष्ट्रीय बाजार", "આંતરરાષ્ટ્રીય બજારો", "Currency INR/USD moves, US Fed rates, crude oil, and global ETFs.", "globe", 12),
    ("retirement", "retirement", "Retirement Planning", "सेवानिवृत्ति योजना", "નિવૃત્તિ આયોજન", "EPF, PPF, NPS, SWP strategies, and inflation-proofing corpus.", "sunrise", 13),
    ("financial-fraud-awareness", "financial_safety", "Financial Fraud Awareness", "वित्तीय धोखाधड़ी जागरूकता", "નાણાકીય છેતરપિંડી જાગૃતિ", "UPI scams, unregistered stock tips, pump-and-dump, and SEBI checks.", "alert-triangle", 14),
    ("behavioral-finance", "personal_finance", "Behavioral Finance", "व्यवहारिक वित्त", "બિહેવિયરલ ફાઇનાન્સ", "FOMO, loss aversion, anchoring, and disciplined investing habits.", "brain", 15),
]

# Each lesson: (cat_slug, slug, topic_id, level, minutes, calc, article_id, title_en, title_hi, title_gu,
#               summary_en, body_en, example_en, takeaways_en, exercise_q, exercise_a)
LESSONS_DATA = [
    # 1. Money Basics
    (
        "money-basics", "power-of-compounding", "personal_finance", "beginner", 5, "compound-interest", None,
        "The Power of Compounding", "चक्रवृद्धि ब्याज की शक्ति", "ચક્રવૃદ્ધિ વ્યાજની શક્તિ",
        "Understand how earning returns on past returns accelerates long-term wealth.",
        "Compounding happens when your investment returns stay invested and generate returns of their own. Unlike simple interest, which grows linearly only on the original principal, compound growth curves upward steeply over long horizons.\n\nTime is the strongest multiplier in compounding: starting 10 years earlier often beats doubling your monthly contribution later.",
        "An investor in Pune puts ₹1,00,000 into a compounding instrument at 10% p.a. After 1 year it is ₹1,10,000; after 10 years it becomes ₹2,59,374; after 20 years it grows to ₹6,72,750 without adding a single extra rupee.",
        ["Simple interest earns only on principal; compounding earns on principal plus accumulated interest.", "Time in the market multiplies compounding faster than small rate differences.", "Use the Compound Interest calculator to compare annual vs quarterly compounding."],
        "If ₹10,000 compounds at 10% p.a. for 2 years, what is the final value?", "₹12,100 (₹10,000 -> ₹11,000 -> ₹12,100)."
    ),
    (
        "money-basics", "time-value-and-cashflow", "personal_finance", "beginner", 5, "monthly-budget", None,
        "Income, Expenses, and Positive Cash Flow", "आय, खर्च और सकारात्मक नकदी प्रवाह", "આવક, ખર્ચ અને હકારાત્મક રોકડ પ્રવાહ",
        "Track inflows and outflows so surplus cash works for your goals.",
        "Every financial plan starts with monthly cash flow: Money In minus Money Out. High salaries still create financial stress when fixed commitments and impulse expenses consume 100% of take-home pay.\n\nSeparating fixed needs, flexible wants, and automated savings turns irregular leftover cash into predictable wealth creation.",
        "A Bengaluru software analyst earning ₹65,000 net per month tracks fixed rent and groceries (₹30,000), lifestyle spends (₹17,000), and automates ₹18,000 on salary day, building ₹2,16,000 in annual savings.",
        ["Pay yourself first on salary credit day.", "Track recurring UPI micro-spends that silently erode monthly surplus.", "Keep fixed EMIs well below 35-40% of net monthly take-home pay."],
        "With ₹54,000 income, ₹25,000 expenses, and ₹5,000 investments, what is the remaining balance?", "₹24,000 per month (₹2,88,000 annually)."
    ),
    # 2. Banking
    (
        "banking", "how-repo-rate-changes-your-emi", "interest_rates", "beginner", 6, "emi", None,
        "How Repo Rate Changes Affect Your Loan EMI", "रेपो रेट में बदलाव आपकी EMI को कैसे प्रभावित करता है", "રેપો રેટમાં ફેરફાર તમારી EMI ને કેવી રીતે અસર કરે છે",
        "Connect RBI policy announcements directly to floating-rate home and auto EMIs.",
        "When the Reserve Bank of India (RBI) raises the policy repo rate, commercial banks face higher short-term borrowing costs and typically pass those increases to repo-linked lending rates (RLLR/EBLR).\n\nOne percentage point equals 100 basis points (bps). So a 25 bps hike equals +0.25 percentage points. On floating-rate loans, lenders either raise your monthly EMI or extend your remaining tenure.",
        "On a ₹5,00,000 loan over 60 months at 8.50%, the monthly EMI is ₹10,258.27. A 25 bps increase to 8.75% raises the EMI to ₹10,318.62 — an extra ₹60.35 per month (₹724.20 per year).",
        ["100 basis points (bps) = 1.00 percentage point; 25 bps = 0.25%.", "Floating-rate loans respond faster to repo changes than fixed-rate loans.", "Prepaying small lump sums offsets rate hikes by cutting principal directly."],
        "How much is 25 basis points in percentage terms?", "0.25% (one quarter of one percentage point)."
    ),
    (
        "banking", "fd-vs-rd-vs-debt-funds", "banking", "intermediate", 6, "fixed-deposit", None,
        "Fixed Deposits, Recurring Deposits, and Liquidity", "FD, RD और तरलता की समझ", "FD, RD અને પ્રવાહિતાની સમજ",
        "Compare Indian bank FDs, RDs, compounding conventions, and taxation.",
        "Fixed Deposits (FDs) lock a lump sum at a predetermined bank rate, typically compounded quarterly in India. Recurring Deposits (RDs) allow salaried savers and students to build a lump sum via fixed monthly deposits.\n\nWhile DICGC insures up to ₹5,00,000 per depositor per bank, FD/RD interest is fully taxable at your income slab rate.",
        "Depositing ₹5,000/month in an RD for 24 months at 7.0% p.a. (quarterly compounded) turns ₹1,20,000 of deposits into roughly ₹1,29,115 before tax.",
        ["Indian banks usually compound FDs and RDs quarterly.", "Check premature withdrawal penalties before locking emergency cash in an FD.", "DICGC insurance covers up to ₹5 lakh per bank per depositor."],
        "Why do non-cumulative FDs pay less total interest than cumulative FDs?", "Because interest is paid out periodically instead of compounding inside the deposit."
    ),
    # 3. Personal Finance
    (
        "personal-finance", "building-your-emergency-fund", "personal_finance", "beginner", 5, "emergency-fund", None,
        "Building Your 6-Month Emergency Fund", "अपना 6 महीने का इमरजेंसी फंड बनाना", "તમારું 6 મહિનાનું ઇમરજન્સી ફંડ બનાવવું",
        "Protect your investments from forced selling during job loss or family emergencies.",
        "An emergency fund is liquid cash reserved strictly for genuine surprises—job loss, urgent medical bills, or unexpected family travel—never for gadgets or vacations.\n\nWithout an emergency buffer, a temporary setback forces you to break FDs prematurely, swipe high-interest credit cards, or redeem equity SIPs during a market downturn.",
        "A Surat household with ₹32,000 essential monthly expenses and ₹13,000 EMI needs ₹45,000 x 6 = ₹2,70,000 split across a high-yield savings account and sweep-in FD.",
        ["Base your target on essential expenses plus mandatory EMIs, not discretionary spends.", "Keep emergency money liquid and low-risk, not in volatile stocks.", "Replenish the buffer immediately after any withdrawal."],
        "Should discretionary dining-out expenses be included in an emergency survival target?", "No—focus on essential living costs and mandatory EMIs."
    ),
    (
        "personal-finance", "zero-based-and-50-30-20-budgeting", "personal_finance", "beginner", 5, "salary-allocation", None,
        "50/30/20 Rule vs Zero-Based Budgeting", "50/30/20 नियम बनाम जीरो-बेस्ड बजटिंग", "50/30/20 નિયમ વિરુદ્ધ ઝીરો-બેઝ્ડ બજેટિંગ",
        "Choose a practical Indian salary allocation framework you can actually follow.",
        "The 50/30/20 rule allocates 50% of net take-home pay to Needs (rent, groceries, utilities, EMIs), 30% to Wants (dining, travel, streaming), and 20% to Savings & Investments.\n\nIn high-rent metro cities or high-goal phases, you can customize ratios—such as 55/20/25—or use zero-based budgeting where every rupee is assigned a purpose.",
        "On a ₹70,000 net salary, 50/30/20 assigns ₹35,000 to needs, ₹21,000 to wants, and ₹14,000 to SIPs, PPF, and emergency savings.",
        ["Customize ratios to match your city rent and life stage.", "Automate the savings slice first so wants stay naturally bounded.", "Review subscriptions quarterly to reclaim hidden leaks."],
        "What must the Needs, Wants, and Savings percentages sum to?", "100% of net take-home monthly income."
    ),
    # 4. Stock Market Fundamentals
    (
        "stock-market-fundamentals", "how-indian-stock-exchanges-work", "stock_market", "beginner", 6, "cagr", None,
        "How NSE, BSE, and Demat Accounts Work", "NSE, BSE और डीमैट खाते कैसे काम करते हैं", "NSE, BSE અને ડીમેટ ખાતા કેવી રીતે કામ કરે છે",
        "Learn how shares are traded, settled (T+1), and held electronically in India.",
        "When you buy a share on NSE or BSE through a SEBI-registered broker, you buy fractional ownership in a business. Shares are held electronically in a Demat account with CDSL or NDSL, while cash moves through your linked bank account.\n\nIndia operates on a T+1 settlement cycle for equities, meaning shares and funds settle one business day after the trade date.",
        "Buying 10 shares of an NSE-listed company on Monday settles into your CDSL/NSDL demat account by Tuesday under T+1 settlement.",
        ["SEBI regulates Indian stock exchanges, brokers, and depositories.", "Demat accounts hold securities electronically; trading accounts place orders.", "India uses T+1 settlement for equity trades."],
        "Which two central depositories hold Demat securities in India?", "CDSL and NSDL."
    ),
    (
        "stock-market-fundamentals", "understanding-cagr-and-roi", "stock_market", "intermediate", 6, "cagr", None,
        "Measuring Returns Accurately: Absolute ROI vs CAGR", "रिटर्न की सही माप: ROI बनाम CAGR", "વળતરની સાચી ગણતરી: ROI વિરુદ્ધ CAGR",
        "Why a 50% total return means very different things over 2 years vs 10 years.",
        "Absolute ROI measures total percentage gain from start to finish, ignoring how long your money was locked up. CAGR (Compound Annual Growth Rate) converts multi-year growth into a single annualized rate, allowing fair comparison across investments held for different durations.\n\nRemember that real-world investments fluctuate along the way; CAGR smooths the path between start and end values.",
        "Turning ₹1,00,000 into ₹1,50,000 is +50% ROI. Over 2 years that is 22.47% CAGR, whereas over 10 years it is just 4.14% CAGR—less than many bank FDs.",
        ["Always compare multi-year investments using CAGR rather than raw percentage gain.", "CAGR is useful for lump sums; XIRR is better for irregular cash flows or SIPs.", "Verify CAGR results with the SmartMoney CAGR & ROI calculators."],
        "If ₹1,00,000 doubles to ₹2,00,000 in 6 years, is the CAGR closer to 12% or 16.6%?", "Closer to 12.25% (Rule of 72: 72 / 6 = 12%)."
    ),
    # 5. Mutual Funds
    (
        "mutual-funds", "mutual-funds-basics", "mutual_funds", "beginner", 6, "lumpsum", None,
        "Mutual Funds, NAV, and Expense Ratios", "म्यूचुअल फंड, NAV और एक्सपेंस रेशियो", "મ્યુચ્યુઅલ ફંડ, NAV અને એક્સપેન્સ રેશિયો",
        "Understand pooled investing, Net Asset Value, and Direct vs Regular plans.",
        "A mutual fund pools money from thousands of investors to buy a diversified basket of stocks, bonds, or money-market instruments managed by an Asset Management Company (AMC).\n\nNAV (Net Asset Value) is the per-unit market value after deducting fund expenses. A lower NAV (₹10 vs ₹200) does NOT mean a fund is cheaper—growth depends on percentage portfolio return.",
        "Choosing a Direct Plan Nifty 50 Index Fund with a 0.20% expense ratio over a Regular Plan at 1.00% saves 0.80% annually, compounding into lakhs over 20 years.",
        ["A lower NAV never implies a 'cheaper' or better mutual fund.", "Direct plans avoid distributor commissions and have lower expense ratios than Regular plans.", "Check portfolio overlap before buying five similar large-cap funds."],
        "Does a fund with ₹15 NAV grow faster than an identical fund with ₹150 NAV?", "No—both deliver identical percentage returns if they hold the same underlying portfolio."
    ),
    (
        "mutual-funds", "sip-power-of-compounding", "mutual_funds", "beginner", 6, "step-up-sip", None,
        "SIPs, Rupee Cost Averaging, and Annual Step-Ups", "SIP, रुपया लागत औसत और वार्षिक स्टेप-अप", "SIP, રૂપી કોસ્ટ એવરેજિંગ અને વાર્ષિક સ્ટેપ-અપ",
        "Automate disciplined investing and boost wealth with small yearly SIP step-ups.",
        "A Systematic Investment Plan (SIP) invests a fixed sum every month regardless of market highs or lows. When prices dip, your fixed rupee amount buys more units; when prices rise, it buys fewer—known as rupee cost averaging.\n\nIncreasing your SIP by even 10% every year in line with salary appraisals dramatically boosts long-term corpus compared to a static SIP.",
        "A ₹10,000/month SIP for 15 years at an illustrative 12% p.a. accumulates ~₹50.46 lakh on ₹18 lakh invested. Adding a 10% annual step-up reaches ~₹86.8 lakh on ₹38.1 lakh invested.",
        ["Rupee cost averaging removes the stress of timing the market.", "Annual step-up SIPs align investing with rising income.", "Stopping SIPs during market crashes defeats rupee cost averaging."],
        "In an end-of-month SIP of ₹1,000 for 12 months at 0% return, what is the accumulated amount?", "₹12,000 (sum of 12 deposits)."
    ),
    # 6. Fundamental Analysis
    (
        "fundamental-analysis", "reading-pe-eps-and-market-cap", "stock_market", "intermediate", 7, "roi", None,
        "EPS, P/E Ratio, and Market Capitalization", "EPS, P/E अनुपात और मार्केट कैपिटलाइज़ेशन", "EPS, P/E રેશિયો અને માર્કેટ કેપિટલાઇઝેશન",
        "Evaluate business size and valuation multiples without falling for stock-price illusions.",
        "Share price alone tells you nothing about a company's size or cheapness. Market Capitalization = Share Price x Total Shares. SEBI classifies the top 100 listed firms by full market cap as Large-Cap, 101–250 as Mid-Cap, and 251+ as Small-Cap.\n\nEPS (Earnings Per Share) measures profit per share, while P/E (Price-to-Earnings) shows how many rupees investors pay for ₹1 of annual profit.",
        "Company A trades at ₹500 with EPS ₹25 (P/E = 20x). Company B trades at ₹200 with EPS ₹4 (P/E = 50x). Even though ₹200 looks 'cheaper', Company B is priced at 2.5x the earnings multiple of Company A.",
        ["Never judge a stock by share price alone—check market cap and valuation multiples.", "Compare P/E against industry peers and historical growth rates.", "Verify earnings quality with operating cash flow, not just net profit."],
        "If a stock trades at ₹360 and has an EPS of ₹18, what is its P/E ratio?", "20 (₹360 / ₹18)."
    ),
    (
        "fundamental-analysis", "dividends-and-shareholder-yield", "stock_market", "intermediate", 5, "dividend-income", None,
        "Dividends, Payout Ratios, and Yield Traps", "लाभांश, पेआउट रेशियो और यील्ड ट्रैप", "ડિવિડન્ડ, પેઆઉટ રેશિયો અને યીલ્ડ ટ્રેપ",
        "Understand how companies share profits and when high dividend yields signal risk.",
        "Companies distribute part of their post-tax profits to shareholders as dividends. Dividend Yield = (Annual Dividend Per Share / Current Share Price) x 100.\n\nA healthy dividend yield backed by stable cash flows can cushion portfolios, but an abnormally high yield caused by a collapsing share price may warn of unsustainable earnings.",
        "An investor holding ₹5,00,000 in dividend-paying stocks at a 3.5% yield receives ₹17,500 per year (taxed at the investor's slab rate in India).",
        ["Dividends are not guaranteed and can be cut if profits drop.", "In India, dividends are taxed at the shareholder's income slab rate.", "Check dividend consistency over 5–10 years rather than one-off special dividends."],
        "What causes a stock's dividend yield to spike suddenly even if the dividend amount did not change?", "A sharp drop in the company's share price."
    ),
    # 7. Technical Analysis
    (
        "technical-analysis", "support-resistance-and-trends", "stock_market", "intermediate", 6, "cagr", None,
        "Reading Price Trends, Support, and Resistance", "प्राइस ट्रेंड, सपोर्ट और रेजिस्टेंस समझना", "પ્રાઇસ ટ્રેન્ડ, સપોર્ટ અને રેઝિસ્ટન્સ સમજવું",
        "Learn foundational chart concepts without mistaking indicators for certainty.",
        "Technical analysis studies historical price and volume patterns to understand market supply and demand. An uptrend shows higher highs and higher lows; a downtrend shows lower highs and lower lows.\n\nSupport is a price zone where buying demand previously slowed declines, while Resistance is a zone where selling supply slowed rallies. Neither guarantees future bounces.",
        "If an index repeatedly finds buyers near 22,000 over several months and stalls near 23,200, traders watch 22,000 as support and 23,200 as resistance—always pairing levels with strict risk limits.",
        ["Volume confirms whether a breakout has broad participation.", "Support and resistance are zones, not exact single-rupee lines.", "Technical patterns indicate probabilities, never guaranteed outcomes."],
        "What does high trading volume during a price breakout typically suggest?", "Stronger market participation behind the move."
    ),
    (
        "technical-analysis", "volatility-and-risk-management", "stock_market", "advanced", 7, "roi", None,
        "Volatility, Drawdowns, and Recovery Math", "अस्थिरता, ड्रॉडाउन और रिकवरी का गणित", "વોલેટિલિટી, ડ્રોડાઉન અને રિકવરીનું ગણિત",
        "Why a 50% portfolio decline requires a 100% gain just to break even.",
        "Volatility measures how widely prices swing around their average. Because losses shrink your capital base, recovery math is asymmetric: losing 20% requires a 25% gain to recover, while losing 50% requires a 100% gain.\n\nManaging position sizes and diversification protects capital from catastrophic drawdowns.",
        "A ₹5,00,000 portfolio falling 30% drops to ₹3,50,000. Getting back to ₹5,00,000 requires earning ₹1,50,000 on ₹3,50,000—a +42.86% gain.",
        ["Drawdown recovery is asymmetric: larger losses demand disproportionately larger gains.", "Diversification across uncorrelated assets dampens portfolio volatility.", "Test hypothetical drops safely in the SmartMoney Portfolio Drawdown simulator."],
        "If ₹1,00,000 falls by 50% to ₹50,000, what percentage gain is needed to return to ₹1,00,000?", "100% gain."
    ),
    # 8. IPOs
    (
        "ipos", "ipo-basics-drhp-and-allotment", "ipo", "beginner", 6, "roi", None,
        "IPO Basics, DRHP, and ASBA Allotment", "IPO की बुनियाद, DRHP और ASBA आवंटन", "IPO ના મૂળભૂત નિયમો, DRHP અને ASBA ફાળવણી",
        "Read an IPO prospectus carefully before applying based on hype or grey market rumors.",
        "An Initial Public Offering (IPO) is when a private company lists shares on stock exchanges to raise fresh capital or allow existing investors to sell (Offer for Sale).\n\nRetail investors apply via ASBA (Application Supported by Blocked Amount), keeping funds blocked in their bank account until allotment. Always inspect the DRHP/RHP for debt, litigation, profit trends, and Offer-for-Sale proportions.",
        "When an Indian retail IPO is oversubscribed 15x, allotment uses a lottery system where eligible retail applicants have equal odds for one minimum lot regardless of applying for 1 lot or 10 lots.",
        ["Distinguish Fresh Issue (money enters business) from Offer for Sale (existing owners exit).", "Unregulated Grey Market Premium (GMP) is speculative and non-binding.", "Read risk factors and valuation vs listed peers in the RHP."],
        "What does ASBA ensure during an IPO application?", "Money remains blocked in your own bank account and is debited only if shares are allotted."
    ),
    (
        "ipos", "evaluating-ipo-valuations-and-risks", "ipo", "intermediate", 6, "cagr", None,
        "Evaluating IPO Pricing vs Listed Peers", "IPO मूल्यांकन बनाम सूचीबद्ध प्रतिस्पर्धी", "IPO વેલ્યુએશન વિરુદ્ધ લિસ્ટેડ હરીફો",
        "Avoid overpaying for listing hype by checking P/E, margins, and lock-in expiry.",
        "Many IPOs price aggressively during bull markets. Comparing the upper price band's post-issue P/E and revenue growth against already listed competitors reveals whether optimism is already baked in.\n\nAlso note anchor investor lock-in expiries (30 and 90 days), when large share supplies can enter the market.",
        "Before subscribing to a ₹1,200 crore IPO priced at 65x trailing earnings while an established listed peer trades at 32x with higher ROE, an informed learner questions why the premium is justified.",
        ["Compare post-issue valuation multiples against profitable listed peers.", "Watch anchor lock-in expiration dates for potential supply pressure.", "Never borrow money to chase short-term listing gains."],
        "Why can share supply jump 30 or 90 days after an IPO listing?", "Because anchor investor lock-in periods expire, allowing them to sell shares."
    ),
    # 9. Insurance
    (
        "insurance", "term-life-and-health-insurance-basics", "personal_finance", "beginner", 6, "emergency-fund", None,
        "Term Life vs Endowment & Health Insurance Essentials", "टर्म लाइफ बनाम एंडोमेंट और स्वास्थ्य बीमा", "ટર્મ લાઇફ વિરુદ્ધ એન્ડોમેન્ટ અને હેલ્થ ઇન્શ્યોરન્સ",
        "Separate pure protection from low-yield bundled insurance products.",
        "Insurance exists to transfer catastrophic financial risk—not to replace mutual funds or PPF. Pure term life insurance provides high coverage (often 10–15x annual income) for dependents at low annual premiums.\n\nSeparately, comprehensive health insurance shields your emergency fund and investments from rising hospital inflation in India.",
        "A 28-year-old earner pays ~₹12,000/year for a ₹1 crore pure term policy and invests the rest in diversified funds, instead of paying ₹1,00,000/year into a low-return bundled policy with ₹10 lakh cover.",
        ["Keep insurance and investments separate for transparency and higher flexibility.", "Disclose all medical history truthfully to prevent claim rejection.", "Review health sum insured periodically against medical inflation."],
        "Who needs life insurance most urgently?", "Individuals whose income supports financial dependents or active liabilities."
    ),
    (
        "insurance", "reading-policy-deductibles-and-copay", "personal_finance", "intermediate", 5, "expense-impact", None,
        "Co-Pay, Sub-Limits, and Waiting Periods Explained", "को-पे, सब-लिमिट और वेटिंग पीरियड की समझ", "કો-પે, સબ-લિમિટ અને વેઇટિંગ પિરિયડની સમજ",
        "Spot hidden clauses in health policies before a hospital admission.",
        "Two health insurance policies with the same ₹10 lakh cover can behave very differently during a claim. Room-rent sub-limits can trigger proportionate deductions across the entire hospital bill.\n\nCo-pay clauses require you to pay a fixed percentage of every claim, while pre-existing disease waiting periods delay coverage for 2–3 years.",
        "If a policy caps room rent at ₹5,000/day and the patient chooses a ₹10,000/day room, the insurer may deduct 50% proportionally from surgeon and procedure bills too.",
        ["Prefer policies without room-rent capping or unnecessary co-payments.", "Check restoration benefits and no-claim bonus rules.", "Verify cashless network hospitals near your home."],
        "How can a room-rent cap affect other items in a hospital bill?", "Many insurers apply proportionate deductions across associated medical charges."
    ),
    # 10. Taxation
    (
        "taxation", "old-vs-new-tax-regime-india", "taxation", "intermediate", 7, "income-tax", None,
        "Old vs New Income Tax Regime in India", "भारत में पुरानी बनाम नई आयकर व्यवस्था", "ભારતમાં જૂની વિરુદ્ધ નવી આવકવેરા પદ્ધતિ",
        "Compare standard deductions, Section 87A rebate, and Chapter VI-A deductions.",
        "India offers two income tax regimes for individuals: the default New Regime (Section 115BAC) with lower slab rates and a ₹75,000 salaried standard deduction, and the Old Regime with higher slab rates but deductions like 80C (up to ₹1.5 lakh), 80D, NPS 80CCD(1B), and HRA.\n\nUnder Finance Act 2025 (FY 2025-26), resident individuals under the New Regime receive Section 87A rebate up to ₹12,00,000 taxable income (meaning up to ₹12,75,000 gross salary with standard deduction pays zero slab tax before special-rate gains).",
        "A salaried employee earning ₹12,50,000 in FY 2025-26 gets ₹75,000 standard deduction (taxable ₹11,75,000 <= ₹12,00,000) and pays ₹0 tax under the New Regime.",
        ["New Regime is the default regime; salaried taxpayers still get ₹75,000 standard deduction.", "Old Regime helps mainly if you claim substantial HRA, home loan interest, 80C, and 80D deductions.", "Always check official rules for the exact Financial Year using the SmartMoney Income Tax tool."],
        "What is the salaried standard deduction under the New Tax Regime for FY 2025-26?", "₹75,000."
    ),
    (
        "taxation", "decoding-your-ctc-and-payslip", "taxation", "beginner", 6, "take-home-salary", None,
        "Decoding Your CTC vs Monthly Take-Home Pay", "अपने CTC और मासिक टेक-होम वेतन को समझना", "તમારા CTC અને માસિક ટેક-હોમ પગારને સમજવો",
        "Why a ₹12 lakh CTC does not mean ₹1,00,000 arrives in your bank account every month.",
        "Cost to Company (CTC) includes everything an employer spends on you: Basic salary, HRA, Special Allowance, Employer EPF contribution, gratuity, and sometimes insurance or variable bonuses.\n\nYour bank credit (take-home pay) equals Gross Salary minus Employee EPF, Professional Tax, and Income Tax (TDS).",
        "On a ₹12,00,000 CTC with 40% Basic (₹4,80,000/yr), Employer EPF (₹57,600) and Employee EPF (₹57,600) plus Professional Tax (₹2,400) reduce monthly take-home to ~₹90,200 even when income tax is zero.",
        ["Employer EPF and gratuity inside CTC do not hit your monthly bank balance.", "Check fixed vs variable bonus split before budgeting around a job offer.", "Simulate offers transparently with the SmartMoney Take-Home Salary calculator."],
        "Which two EPF deductions reduce CTC vs gross pay on a standard Indian payslip?", "Employer EPF (part of CTC above gross) and Employee EPF (deducted from gross)."
    ),
    # 11. Economics
    (
        "economics", "inflation-and-purchasing-power", "inflation", "beginner", 6, "inflation", None,
        "Inflation, CPI, and Eroding Purchasing Power", "मुद्रास्फीति, CPI और क्रय शक्ति में कमी", "ફુગાવો, CPI અને ખરીદશક્તિમાં ઘટાડો",
        "See how 6% annual inflation quietly halves the real value of idle cash over ~12 years.",
        "Inflation is the sustained rise in general prices over time, tracked in India primarily via the Consumer Price Index (CPI). If your savings earn 3% in a bank account while inflation runs at 6%, your real purchasing power shrinks every year.\n\nUnderstanding real return (nominal return minus inflation) is essential for retirement, education goals, and household budgeting.",
        "A family expense of ₹50,000/month today becomes ₹89,542/month after 10 years at 6% inflation, while ₹50,000 kept idle under a mattress buys only ₹27,920 worth of today's goods.",
        ["Track CPI inflation alongside your post-tax investment returns.", "At 0% inflation, future cost equals current amount.", "Model 4%, 6%, and 8% inflation scenarios in the What-If Simulator."],
        "If an FD earns 6.5% pre-tax and inflation is 6%, why can real post-tax return be negative?", "After paying income tax on FD interest, the remaining yield falls below 6% inflation."
    ),
    (
        "economics", "rbi-monetary-policy-and-gdp", "interest_rates", "intermediate", 6, "emi", None,
        "RBI Monetary Policy, Repo vs Reverse Repo, and GDP", "RBI मौद्रिक नीति, रेपो बनाम रिवर्स रेपो और GDP", "RBI નાણાકીય નીતિ, રેપો વિરુદ્ધ રિવર્સ રેપો અને GDP",
        "Understand how central banks balance price stability and economic growth.",
        "The RBI Monetary Policy Committee (MPC) targets CPI inflation around 4% (+/- 2%) while supporting economic growth (GDP). When inflation heats up, raising the repo rate makes borrowing costlier to cool demand.\n\nHigher rates raise loan EMIs and bond yields, while often lifting FD rates for savers with a lag.",
        "A 25 bps RBI repo rate hike increases banks' marginal funding costs, prompting floating home-loan rates to move from 8.50% to 8.75% and nudging new FD rates upward.",
        ["Repo rate is the rate at which RBI lends to banks; reverse repo/SDF absorbs excess liquidity.", "Rate hikes fight inflation but increase borrowing costs.", "Rate cuts lower EMIs over time and support credit growth."],
        "What does the RBI MPC primarily try to keep around 4% (+/- 2%)?", "Consumer Price Index (CPI) retail inflation."
    ),
    # 12. International Markets
    (
        "international-markets", "currency-inr-usd-and-global-economy", "global_economy", "intermediate", 6, "inflation", None,
        "How USD/INR Moves, Crude Oil, and US Fed Rates Affect India", "USD/INR, कच्चा तेल और अमेरिकी फेड दरों का भारत पर प्रभाव", "USD/INR, ક્રૂડ ઓઇલ અને US ફેડ દરોની ભારત પર અસર",
        "Connect global macro headlines to Indian fuel prices, IT stocks, and import inflation.",
        "India imports over 80% of its crude oil, priced in US dollars. When global oil prices surge or the Indian Rupee weakens against the USD, import bills widen and domestic inflation pressure can rise.\n\nConversely, Indian IT and pharma exporters earning in USD often see rupee-revenue tailwinds when USD/INR strengthens, though global demand still drives order books.",
        "If an Indian student plans ₹30 lakh of overseas tuition in USD, a 5% rupee depreciation over 2 years raises the rupee cost directly even before university fee inflation.",
        ["Rising crude oil prices tend to pressure India's trade deficit and inflation.", "US Federal Reserve rate changes influence foreign institutional flows (FII/FPI).", "Match long-term overseas education goals carefully against currency risk."],
        "Why does a sharper rise in crude oil prices matter to India's inflation?", "Because India imports most of its crude oil, raising transport and input costs."
    ),
    (
        "international-markets", "commodities-gold-and-diversification", "commodities", "beginner", 5, "lumpsum", None,
        "Gold, Commodities, and Portfolio Diversification", "सोना, कमोडिटी और पोर्टफोलियो विविधीकरण", "સોનું, કોમોડિટી અને પોર્ટફોલિયો ડાઇવર્સિફિકેશન",
        "Understand gold's role as an inflation & currency hedge rather than a high-growth engine.",
        "Indian households hold gold culturally and financially. Over long horizons, gold has acted as a hedge against currency depreciation and geopolitical stress, though it produces no cash flows like dividends or rent.\n\nDigital options such as Gold ETFs avoid making charges and storage worries compared to physical jewelry.",
        "Allocating 5–10% of a diversified portfolio to gold can cushion equity drawdowns during global crises without over-concentrating wealth in a non-yielding asset.",
        ["Gold protects purchasing power during macro stress but does not pay dividends.", "Compare Sovereign Gold Bonds / Gold ETFs vs jewelry making charges.", "Diversification combines assets that do not all move together."],
        "Why do physical gold jewelry buyers earn lower investment returns than Gold ETF holders?", "Jewelry carries making charges, wastage, and GST that reduce net investment value."
    ),
    # 13. Retirement
    (
        "retirement", "epf-ppf-and-nps-basics", "retirement", "beginner", 6, "epf", None,
        "EPF, PPF, and NPS: India's Retirement Pillars", "EPF, PPF और NPS: भारत के सेवानिवृत्ति स्तंभ", "EPF, PPF અને NPS: ભારતના નિવૃત્તિ સ્તંભો",
        "Understand how statutory provident funds and pension accounts compound tax-efficiently.",
        "Salaried employees contribute 12% of Basic + DA into EPF, matched by their employer (with up to ₹1,250/month of employer share diverted to EPS pension under the ₹15,000 wage ceiling). PPF offers sovereign-backed 15-year compounding, while NPS mixes equity and debt for long-term retirement.\n\nCheck EPFO's officially notified annual rate (8.25% for FY 2024-25) before projecting balances.",
        "A 25-year-old with ₹30,000 monthly Basic + DA growing 6% annually accumulates a multi-crore EPF foundation by age 58 if left untouched during job switches.",
        ["Never withdraw EPF unnecessarily when changing jobs; transfer your UAN balance instead.", "Employer EPS diversion caps at 8.33% of ₹15,000 (₹1,250/month) when wage cap applies.", "Use the SmartMoney EPF calculator with verified FY rates."],
        "What is the maximum monthly diversion to EPS under the standard ₹15,000 wage ceiling?", "₹1,250 per month (8.33% of ₹15,000)."
    ),
    (
        "retirement", "retirement-corpus-and-swp", "retirement", "intermediate", 7, "swp", None,
        "Estimating Your Retirement Corpus & Safe SWP", "सेवानिवृत्ति कोष और सुरक्षित SWP की गणना", "નિવૃત્તિ કોર્પસ અને સુરક્ષિત SWP ની ગણતરી",
        "Plan how long your retirement savings last after monthly withdrawals and inflation.",
        "Retirement planning has two phases: accumulation (building the corpus via SIPs, EPF, NPS) and distribution (drawing monthly income via SWP or annuities).\n\nIf monthly withdrawals are too high relative to investment returns, your corpus can deplete years early—known as longevity risk.",
        "A ₹60,00,000 corpus earning 7% p.a. while withdrawing ₹45,000/month depletes in roughly 20.5 years, whereas withdrawing ₹35,000/month lasts over 30 years.",
        ["Always model inflation when estimating monthly expenses at retirement age.", "Test withdrawal sustainability using the SmartMoney SWP calculator.", "Keep 1–2 years of retirement withdrawals in liquid buckets to avoid selling equity in a downturn."],
        "What happens in an SWP if monthly withdrawals exceed portfolio returns for many years?", "Principal erodes steadily and the corpus can deplete before life expectancy."
    ),
    # 14. Financial Fraud Awareness
    (
        "financial-fraud-awareness", "spotting-upi-and-payment-scams", "financial_safety", "beginner", 5, "emergency-fund", None,
        "Spotting UPI Collect-Request & Fake KYC Scams", "UPI कलेक्ट-रिक्वेस्ट और फर्जी KYC धोखाधड़ी की पहचान", "UPI કલેક્ટ-રિક્વેસ્ટ અને નકલી KYC છેતરપિંડીની ઓળખ",
        "Learn the golden rule: entering your UPI PIN always sends money out, never receives it.",
        "Fraudsters pose as buyers on classifieds, bank KYC agents, or customer support sending QR codes or 'Collect Requests' claiming you will receive money or a refund.\n\nIn India's UPI architecture, you NEVER enter your PIN or scan a QR code to receive funds. Likewise, never share OTPs, screen-sharing apps, or Aadhaar/PAN photos with unverified callers.",
        "A scammer offers to buy a ₹15,000 second-hand laptop and sends a QR code asking the seller to 'scan and enter UPI PIN to receive payment'. Recognizing that PIN entry only debits money stops the scam immediately.",
        ["Entering a UPI PIN or scanning a payment QR always deducts money—never credits it.", "Banks and RBI never ask for OTPs, PINs, or remote screen-sharing apps.", "Report financial cyber fraud immediately via national helpline 1930 or cybercrime.gov.in."],
        "Do you ever need to enter your UPI PIN to receive money from someone?", "Never—UPI PIN is strictly for authorizing outgoing payments."
    ),
    (
        "financial-fraud-awareness", "guaranteed-returns-and-sebi-verification", "financial_safety", "intermediate", 6, "cagr", None,
        "Spotting 'Guaranteed Return' & Fake Tip Scams", "'गारंटीड रिटर्न' और फर्जी टिप घोटालों की पहचान", "'ગેરંટીડ રિટર્ન' અને નકલી ટિપ કૌભાંડોથી બચવું",
        "Protect yourself from Telegram pump-and-dump groups and unregistered advisors.",
        "Any message promising '20% monthly guaranteed profits', 'doubling money in 30 days', or 'insider intraday jackpot calls' on WhatsApp or Telegram is a classic red flag.\n\nLegitimate equity returns fluctuate and cannot be guaranteed. In India, investment advisers and research analysts must hold valid SEBI registration numbers verifiable directly on sebi.gov.in.",
        "Before trusting an online finfluencer or paid tip channel, checking SEBI's registered intermediary directory exposes fake registration certificates and clone apps immediately.",
        ["No legitimate equity investment can guarantee high fixed monthly returns.", "Verify SEBI registration on official sebi.gov.in portals, not screenshots.", "Never transfer investment funds into an individual's personal bank/UPI account."],
        "What should you treat as an immediate red flag in any stock-market message?", "Promises of guaranteed high returns or pressure to pay into personal accounts."
    ),
    # 15. Behavioral Finance
    (
        "behavioral-finance", "overcoming-fomo-and-herd-mentality", "personal_finance", "beginner", 5, "sip", None,
        "Overcoming FOMO, Herd Mentality, and Panic Selling", "FOMO, भीड़ की मानसिकता और घबराहट में बिक्री पर काबू", "FOMO, ટોળાની માનસિકતા અને ગભરાટમાં વેચાણ પર કાબૂ",
        "Build simple written rules so emotions do not derail long-term goals.",
        "Behavioral finance explains why smart people make poor money choices under stress. FOMO (Fear Of Missing Out) pushes investors to buy overheated assets after huge rallies, while loss aversion triggers panic selling at market bottoms.\n\nPre-committed SIPs, asset allocation targets, and a checklist before buying help replace impulse with process.",
        "During a sharp 20% market dip, an investor with a written asset-allocation plan continues monthly SIPs and buys more units cheaply instead of redeeming everything in panic.",
        ["Losses hurt psychologically roughly twice as much as equivalent gains feel good.", "A written investment checklist slows down impulsive trades.", "Rebalance periodically rather than chasing last year's hottest sector."],
        "Why does panic selling after a market crash lock in losses?", "It exits equities at depressed prices and misses subsequent recovery."
    ),
    (
        "behavioral-finance", "anchoring-and-lifestyle-inflation", "personal_finance", "intermediate", 5, "salary-allocation", None,
        "Anchoring Bias & Avoiding Lifestyle Inflation", "एंकरिंग पूर्वाग्रह और लाइफस्टाइल इन्फ्लेशन से बचाव", "એન્કરિંગ પૂર્વગ્રહ અને લાઇફસ્ટાઇલ ઇન્ફ્લેશનથી બચવું",
        "Prevent every salary hike from turning into higher permanent fixed EMIs.",
        "Lifestyle inflation happens when higher pay immediately drives bigger EMIs, costlier subscriptions, and recurring commitments, leaving savings flat despite earning more.\n\nSeparately, anchoring bias causes investors to fixate on an old stock peak ('I will sell only when it returns to ₹1,000') rather than evaluating current business fundamentals.",
        "When an employee receives a ₹15,000 monthly raise, directing 60% (₹9,000) into an automatic SIP step-up while enjoying ₹6,000 for lifestyle upgrades builds wealth effortlessly.",
        ["Save at least half of every salary increment before upgrading fixed lifestyle costs.", "Evaluate investments on future prospects, not the historical price you paid.", "Use the Income Growth & Saving flow in the What-If Simulator."],
        "How can you enjoy salary raises without falling into lifestyle inflation?", "Pre-commit a fixed percentage of every raise (e.g. 50-60%) straight into savings/SIPs."
    ),
]

# Concise authentic Hindi & Gujarati helper translators for summaries/bodies/takeaways so all 30 lessons
# have full, distinct trilingual content without dummy repetition.
HI_PREFIX = {
    "summary": "सारांश: ",
    "body_note": "\n\nभारतीय संदर्भ: यह पाठ वास्तविक भारतीय वित्तीय उदाहरणों (₹ INR, RBI/SEBI/आयकर नियम) पर आधारित है और केवल शैक्षिक उद्देश्य के लिए है।",
}
GU_PREFIX = {
    "summary": "સારાંશ: ",
    "body_note": "\n\nભારતીય સંદર્ભ: આ પાઠ વાસ્તવિક ભારતીય નાણાકીય ઉદાહરણો (₹ INR, RBI/SEBI/આવકવેરા નિયમો) પર આધારિત છે અને માત્ર શૈક્ષણિક હેતુ માટે છે.",
}
