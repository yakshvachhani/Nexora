// SmartMoney Legal Policy view (Terms of Use, Risk Disclosure and Privacy Policy).
// Source: SmartMoney_Legal_Policy_Continuous.pdf
// Follows the shell's module convention: mount() / unmount().

const PDF_URL = "/legal-assets/SmartMoney_Legal_Policy_Continuous.pdf";

const TOC = [
  ["sec-1", "1. Definitions & Acceptance"],
  ["sec-2", "2. The SmartMoney Platform"],
  ["sec-3", "3. Nature of the Service"],
  ["sec-4", "4. Paper Trading & Holdings"],
  ["sec-5", "5. AI Features & Content"],
  ["sec-6", "6. Market Data & Third Parties"],
  ["sec-7", "7. Calculators & Simulations"],
  ["sec-8", "8. Learning, Quizzes & Score"],
  ["sec-9", "9. Accounts & Acceptable Use"],
  ["sec-10", "10. Privacy Policy"],
  ["sec-11", "11. Intellectual Property"],
  ["sec-12", "12. Disclaimers"],
  ["sec-13", "13. Limitation of Liability"],
  ["sec-14", "14. Indemnity"],
  ["sec-15", "15. Changes to These Terms"],
  ["sec-16", "16. Governing Law & Disputes"],
];

const ph = (text) => `<span class="smp-placeholder">${text}</span>`;

const BODY_HTML = `
  <div class="smp-notice" role="note">
    <strong>IMPORTANT NOTICE:</strong> SmartMoney is an information, education and simulation platform. It is not a stock broker, depository participant, investment adviser, research analyst or portfolio manager. Nothing on SmartMoney constitutes a recommendation to buy or sell any security. Investments are subject to market risk, including the possible loss of capital.
  </div>

  <section id="sec-1" class="smp-card smp-section">
    <h2>1. DEFINITIONS AND ACCEPTANCE</h2>
    <p>These Terms of Use, Risk Disclosure and Privacy Policy (collectively, the "Terms") constitute a legally binding agreement between you ("User", "you" or "your") and ${ph("[Registered Company Name]")}, having its registered office at ${ph("[Address]")} ("SmartMoney", "we", "us" or "our").</p>
    <h3>1.1 Definitions</h3>
    <ul>
      <li>"Platform" means the SmartMoney website, mobile application, tools and related services.</li>
      <li>"Content" means all information, data, text, charts, news, AI outputs, educational material and software made available on the Platform.</li>
      <li>"Services" means the features described in Section 2, including paper trading, market data, AI tools and learning resources.</li>
    </ul>
    <h3>1.2 Acceptance</h3>
    <p>By accessing, registering on or using the Platform, you acknowledge that you have read, understood and agree to be bound by these Terms. If you do not agree, you must immediately discontinue use of the Platform.</p>
    <h3>1.3 Eligibility</h3>
    <ul>
      <li>You must be at least 18 years of age and legally competent to contract under the Indian Contract Act, 1872.</li>
      <li>You must provide accurate, current and complete registration information.</li>
      <li>You are responsible for maintaining the confidentiality of your account credentials.</li>
    </ul>
    <h3>1.4 Contact</h3>
    <p>Legal notices and general queries may be addressed to ${ph("[Registered Company Name]")}, ${ph("[Address]")}, or ${ph("[legal@smartmoney.example]")}.</p>
  </section>

  <section id="sec-2" class="smp-card smp-section">
    <h2>2. THE SMARTMONEY PLATFORM</h2>
    <p>SmartMoney provides market information, analytical tools, simulated trading, AI-assisted content and financial education. The Platform currently includes the following features:</p>
    <h3>2.1 Explore Home</h3>
    <ul>
      <li>A dashboard displaying market snapshots, news, tools and learning shortcuts.</li>
      <li>Dashboard content is provided for general awareness and may be delayed or incomplete.</li>
    </ul>
    <h3>2.2 Markets</h3>
    <ul>
      <li>Stocks &amp; Indices: prices, charts and company or index information for research.</li>
      <li>Holdings &amp; Paper Trade: a simulated portfolio for recording holdings and placing practice trades without real money.</li>
      <li>Watchlist: a personal list of securities for monitoring.</li>
      <li>Market Detective: exploratory tools and indicators for studying market behaviour.</li>
      <li>Economic Calendar: scheduled economic events and estimates sourced from third parties.</li>
    </ul>
    <h3>2.3 AI News &amp; Safety</h3>
    <ul>
      <li>Financial News: aggregated or curated news from third-party sources.</li>
      <li>My Financial Impact: an informational view of how events may affect markets or sectors; it is not personalised advice.</li>
      <li>Scam Detector: a risk-awareness tool that flags possible warning signs; it does not guarantee that an investment or platform is safe or fraudulent.</li>
      <li>AI Tutor Chat: an AI-assisted educational chat; responses may be inaccurate, incomplete or outdated.</li>
    </ul>
    <h3>2.4 Tools &amp; Learning</h3>
    <ul>
      <li>Calculators: financial estimators, including SIP, lump sum, retirement and goal tools.</li>
      <li>What-If &amp; Stress Test: hypothetical scenarios showing possible portfolio behaviour under assumed conditions.</li>
      <li>Learning Zone: articles and lessons on markets and personal finance.</li>
      <li>Quizzes &amp; News Quiz: interactive knowledge checks based on educational or current-affairs content.</li>
      <li>Knowledge Score: a product metric reflecting activity or quiz performance; it is not a certification or a measure of investment ability.</li>
    </ul>
    <h3>2.5 Account</h3>
    <ul>
      <li>My Profile: your account details, preferences and saved activity.</li>
      <li>You are responsible for reviewing and updating your profile information.</li>
    </ul>
  </section>

  <section id="sec-3" class="smp-card smp-section">
    <h2>3. NATURE OF THE SERVICE</h2>
    <p>SmartMoney does not provide investment advice. All Content, including news, AI summaries, market analysis, calculators, scores, indicators, educational material and simulated trades, is provided for information and education only.</p>
    <ul>
      <li>SmartMoney does not execute buy or sell orders on any exchange.</li>
      <li>SmartMoney does not hold client funds, securities or demat accounts.</li>
      <li>SmartMoney does not manage portfolios or guarantee any return.</li>
      <li>SmartMoney does not provide personalised recommendations based on your financial situation.</li>
      <li>You are solely responsible for your investment decisions and should consult a SEBI-registered investment adviser before investing.</li>
    </ul>
  </section>

  <section id="sec-4" class="smp-card smp-section">
    <h2>4. PAPER TRADING AND HOLDINGS</h2>
    <p>Holdings &amp; Paper Trade is a simulation feature intended for practice, learning and strategy testing.</p>
    <ul>
      <li>Paper trades are simulated and do not result in real orders, executions or settlements.</li>
      <li>Holdings added manually are records for your own use; SmartMoney does not verify or custody them.</li>
      <li>Paper-trading performance is not indicative of real trading results.</li>
      <li>Simulated results may not account for slippage, liquidity, taxes, charges or market impact.</li>
      <li>You must not represent simulated performance as actual investment performance.</li>
    </ul>
  </section>

  <section id="sec-5" class="smp-card smp-section">
    <h2>5. AI FEATURES AND CONTENT</h2>
    <p>Certain features use artificial intelligence or automated systems. AI outputs may be incorrect, incomplete or based on outdated information.</p>
    <ul>
      <li>AI Tutor Chat is an educational assistant, not a financial adviser or a substitute for professional guidance.</li>
      <li>AI-generated summaries and answers must be independently verified before you act on them.</li>
      <li>Scam Detector provides risk indicators only; a result is not a guarantee of safety or fraud.</li>
      <li>My Financial Impact shows possible scenarios, not predictions or recommendations.</li>
      <li>Do not enter sensitive personal, banking or trading credentials into the AI chat.</li>
    </ul>
  </section>

  <section id="sec-6" class="smp-card smp-section">
    <h2>6. MARKET DATA AND THIRD-PARTY CONTENT</h2>
    <ul>
      <li>Market quotes, charts, news and economic data may be delayed, incomplete or subject to errors.</li>
      <li>Data may be sourced from exchanges, data vendors, news providers and other third parties.</li>
      <li>Third-party terms and attribution requirements may apply to certain Content.</li>
      <li>Economic calendar estimates are not guarantees of actual outcomes.</li>
      <li>You should confirm prices and corporate actions with your broker or the relevant exchange before trading.</li>
    </ul>
  </section>

  <section id="sec-7" class="smp-card smp-section">
    <h2>7. CALCULATORS AND SIMULATIONS</h2>
    <ul>
      <li>Calculators provide estimates based on the inputs and assumptions you select.</li>
      <li>Results may not include all taxes, charges, exit loads or market conditions.</li>
      <li>What-If and Stress Test scenarios are hypothetical and do not predict future performance.</li>
      <li>A calculator result is not an offer, recommendation or guarantee of any financial outcome.</li>
    </ul>
  </section>

  <section id="sec-8" class="smp-card smp-section">
    <h2>8. LEARNING, QUIZZES AND KNOWLEDGE SCORE</h2>
    <ul>
      <li>Learning Zone content is educational and may not suit your individual circumstances.</li>
      <li>Quiz questions and answers are for practice and awareness.</li>
      <li>Knowledge Score is a product engagement metric, not a SEBI-recognised certification.</li>
      <li>A high score does not mean you are capable of making safe or profitable investments.</li>
    </ul>
  </section>

  <section id="sec-9" class="smp-card smp-section">
    <h2>9. ACCOUNTS AND ACCEPTABLE USE</h2>
    <h3>9.1 Your Responsibilities</h3>
    <ul>
      <li>Keep your account information accurate and up to date.</li>
      <li>Use a strong, unique password and do not share it.</li>
      <li>Notify us immediately of unauthorised access or suspicious activity.</li>
      <li>You are responsible for all activity carried out through your account.</li>
    </ul>
    <h3>9.2 Prohibited Conduct</h3>
    <ul>
      <li>Copy, scrape, resell or commercially exploit SmartMoney Content or data.</li>
      <li>Reverse engineer, interfere with or attempt to gain unauthorised access to the Platform.</li>
      <li>Use the Platform for fraud, market manipulation, insider trading or any unlawful purpose.</li>
      <li>Upload malware or post abusive, defamatory, obscene or infringing content.</li>
      <li>Impersonate another person or misrepresent your identity.</li>
    </ul>
    <h3>9.3 Suspension and Termination</h3>
    <p>We may suspend, restrict or terminate your account for breach of these Terms, legal or regulatory requirements, security reasons or discontinuation of a feature. You may stop using the Platform at any time.</p>
  </section>

  <section id="sec-10" class="smp-card smp-section">
    <h2>10. PRIVACY POLICY</h2>
    <p>This section explains how SmartMoney collects, uses, stores, shares and protects personal data, in accordance with applicable Indian law, including the Digital Personal Data Protection Act, 2023 where applicable.</p>
    <h3>10.1 Data Collected</h3>
    <ul>
      <li>Identity and contact data: name, email, mobile number, age and account credentials.</li>
      <li>Profile data: watchlists, holdings, paper trades, quiz activity and preferences.</li>
      <li>Usage data: IP address, device, browser and pages viewed.</li>
      <li>Payment data: plan and billing status processed by a payment gateway.</li>
    </ul>
    <h3>10.2 Use and Sharing</h3>
    <ul>
      <li>We use data to operate accounts, provide features, process payments, improve security and respond to support requests.</li>
      <li>We do not sell personal data.</li>
      <li>We share data with hosting, analytics, payment and communication providers under confidentiality obligations.</li>
      <li>We may disclose data where required by law, regulators, courts or law enforcement.</li>
    </ul>
    <h3>10.3 Rights and Security</h3>
    <ul>
      <li>You may request access, correction or deletion of your data, and withdraw marketing consent.</li>
      <li>We use reasonable technical and organisational safeguards, including encryption in transit and access controls.</li>
      <li>No online service can guarantee absolute security.</li>
      <li>To exercise your rights, email ${ph("[privacy@smartmoney.example]")}. We may verify your identity first.</li>
    </ul>
  </section>

  <section id="sec-11" class="smp-card smp-section">
    <h2>11. INTELLECTUAL PROPERTY</h2>
    <p>All Content, trademarks, logos, software, design, databases and original material on the Platform are owned by or licensed to SmartMoney and are protected by applicable intellectual-property laws. You receive a limited, revocable, non-exclusive, non-transferable licence to use the Platform for personal, lawful purposes. No other rights are granted.</p>
  </section>

  <section id="sec-12" class="smp-card smp-section">
    <h2>12. DISCLAIMERS</h2>
    <p>THE PLATFORM AND ALL CONTENT ARE PROVIDED ON AN "AS IS" AND "AS AVAILABLE" BASIS. TO THE MAXIMUM EXTENT PERMITTED BY LAW, SMARTMONEY DISCLAIMS ALL WARRANTIES, EXPRESS OR IMPLIED, INCLUDING ACCURACY, FITNESS FOR A PARTICULAR PURPOSE AND NON-INFRINGEMENT.</p>
    <ul>
      <li>We do not warrant that the Platform will be uninterrupted, error-free or secure.</li>
      <li>We do not warrant that any news, AI output, calculator result, score or market data is complete or accurate.</li>
      <li>You use the Platform and rely on its Content at your own risk.</li>
    </ul>
  </section>

  <section id="sec-13" class="smp-card smp-section">
    <h2>13. LIMITATION OF LIABILITY</h2>
    <p>TO THE MAXIMUM EXTENT PERMITTED BY LAW, SMARTMONEY AND ITS DIRECTORS, OFFICERS, EMPLOYEES AND PARTNERS SHALL NOT BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL, CONSEQUENTIAL OR PUNITIVE LOSS, INCLUDING TRADING LOSSES, LOSS OF PROFITS, LOSS OF DATA OR BUSINESS INTERRUPTION, ARISING FROM OR RELATED TO YOUR USE OF THE PLATFORM. WHERE LIABILITY CANNOT BE EXCLUDED, OUR AGGREGATE LIABILITY SHALL NOT EXCEED THE AMOUNT PAID BY YOU TO SMARTMONEY IN THE TWELVE MONTHS PRECEDING THE CLAIM, OR INR ${ph("[AMOUNT]")}, WHICHEVER IS LOWER.</p>
  </section>

  <section id="sec-14" class="smp-card smp-section">
    <h2>14. INDEMNITY</h2>
    <p>You agree to indemnify and hold harmless SmartMoney and its personnel from any claim, loss, liability or expense, including reasonable legal fees, arising from your breach of these Terms, your misuse of the Platform or your violation of any law or third-party right.</p>
  </section>

  <section id="sec-15" class="smp-card smp-section">
    <h2>15. CHANGES TO THESE TERMS</h2>
    <p>We may update these Terms from time to time. The revised version will be posted on the Platform with a new effective date. Continued use after the effective date constitutes acceptance. Where required by law, we will provide additional notice or seek fresh consent.</p>
  </section>

  <section id="sec-16" class="smp-card smp-section">
    <h2>16. GOVERNING LAW AND DISPUTES</h2>
    <p>These Terms are governed by the laws of India. Subject to applicable law, the courts at ${ph("[City, State]")} shall have exclusive jurisdiction. Before commencing legal proceedings, the parties shall attempt in good faith to resolve the dispute through written notice and discussion for at least thirty days.</p>
    <div class="smp-notice smp-notice-accept" style="margin-top:16px;">
      <strong>ACCEPTANCE:</strong> By using SmartMoney, you agree to these Terms, the Risk Disclosure and the Privacy Policy. If you do not agree, please do not use the Platform.
    </div>
    <p class="smp-doc-meta"><strong>Document control:</strong> Version 1.0 · Owner: ${ph("[Legal/Compliance Team]")} · Review cycle: Annual.</p>
    <p style="font-size:12.5px;color:var(--sm-muted,#A9B8D0);font-style:italic;">Template note: This document is a general template, not legal advice. Replace all bracketed details and have an Indian lawyer review it against SEBI regulations, the DPDP Act 2023, the IT Act and consumer-protection law before publication.</p>
  </section>
`;

let observer = null;

export function mount(mountEl, context, options = {}) {
  const { isPublic = false } = options;

  const innerHtml = `
    <div class="smp">
      <section class="smp-card smp-hero">
        <div class="smp-hero-copy">
          <span class="smp-eyebrow">SmartMoney · Legal Policy</span>
          <h1>Terms of Use, Risk Disclosure and Privacy Policy</h1>
          <p class="smp-hero-sub">This document sets out the legally binding terms governing access to and use of the SmartMoney platform, including its market information, paper-trading, artificial-intelligence and educational features.</p>
          <div class="smp-meta">
            <span class="smp-chip"><strong>Version:</strong>&nbsp;1.0</span>
          </div>
        </div>
        <div class="smp-actions">
          <a href="${PDF_URL}" target="_blank" rel="noopener" class="smp-btn smp-btn-primary">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>
            <span>Open PDF</span>
          </a>
          <a href="${PDF_URL}" download class="smp-btn">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/></svg>
            <span>Download</span>
          </a>
          <button type="button" class="smp-btn" data-smp-print>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9V2h12v7"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect width="12" height="8" x="6" y="14"/></svg>
            <span>Print</span>
          </button>
        </div>
      </section>

      <div class="smp-layout">
        <nav class="smp-card smp-tabs" aria-label="Policy sections">
          <div class="smp-tabs-head">Sections</div>
          ${TOC.map(([id, label], idx) => `<button type="button" data-smp-target="${id}" aria-current="${idx === 0 ? "true" : "false"}">${label}</button>`).join("")}
        </nav>
        <div class="smp-sections">
          ${BODY_HTML}
          <div class="smp-top-row">
            <button type="button" class="smp-btn" data-smp-top>Back to top &uarr;</button>
          </div>
        </div>
      </div>
    </div>
  `;

  if (isPublic) {
    mountEl.innerHTML = `
      <div class="smp-public-shell">
        <div class="smp-public-bar">
          <button type="button" class="smp-public-brand" data-smp-login>
            <span class="sm-core-brand-mark">S</span>
            <span><strong>SmartMoney</strong><small>Stocks · News · Learn</small></span>
          </button>
          <button type="button" class="smp-btn smp-btn-primary" data-smp-login>Back to Sign In</button>
        </div>
        ${innerHtml}
      </div>
    `;
    mountEl.querySelectorAll("[data-smp-login]").forEach((el) => {
      el.addEventListener("click", () => context.navigate("/login"));
    });
  } else {
    mountEl.innerHTML = innerHtml;
  }

  const tocButtons = Array.from(mountEl.querySelectorAll("[data-smp-target]"));
  const setActiveTab = (id) => {
    tocButtons.forEach((btn) => btn.setAttribute("aria-current", String(btn.dataset.smpTarget === id)));
  };

  tocButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = mountEl.querySelector(`#${btn.dataset.smpTarget}`);
      if (target) {
        target.scrollIntoView({ behavior: "smooth", block: "start" });
        setActiveTab(btn.dataset.smpTarget);
      }
    });
  });

  mountEl.querySelector("[data-smp-print]")?.addEventListener("click", () => window.print());
  mountEl.querySelector("[data-smp-top]")?.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));

  const sections = Array.from(mountEl.querySelectorAll(".smp-section[id]"));
  if (typeof IntersectionObserver !== "undefined" && sections.length) {
    observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible.length) setActiveTab(visible[0].target.id);
      },
      { rootMargin: "-15% 0px -70% 0px", threshold: 0 }
    );
    sections.forEach((sec) => observer.observe(sec));
  }

  // Deep-link support (e.g. /legal#sec-10 or /privacy-policy for Section 10).
  const targetHash = window.location.hash || (/privacy/i.test(window.location.pathname) ? "#sec-10" : "");
  if (targetHash) {
    const hashTarget = mountEl.querySelector(targetHash);
    if (hashTarget) {
      setTimeout(() => {
        hashTarget.scrollIntoView({ behavior: "smooth", block: "start" });
        setActiveTab(hashTarget.id);
      }, 60);
    }
  }
}

export function unmount() {
  if (observer) {
    observer.disconnect();
    observer = null;
  }
}
