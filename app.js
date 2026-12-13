/* =========================================================
   절세ETF허브 — 계산 로직 (2026년 세법 기준)
   - 순수 계산 함수는 Node에서도 require 할 수 있습니다(테스트용).
   - 모든 계산은 브라우저에서만 수행되며 서버로 전송하지 않습니다.
   ========================================================= */
(function () {
  'use strict';

  /* ---------------- 기준 상수 ---------------- */
  var CONST = {
    // RIA 기간별 공제율 (2026년 매도 결제일 기준)
    PERIOD_RATES: [1, 0.8, 0.5],
    PERIOD_LABELS: ['2026.1.1~5.31', '2026.6.1~7.31', '2026.8.1~12.31'],
    RIA_LIMIT: 5000,          // 만원, 1인 합산 납입(매도) 한도
    BASIC_DEDUCTION: 250,     // 만원, 양도소득 기본공제
    CAPITAL_GAINS_RATE: 0.22, // 소득세 20% + 지방소득세 2%
    ISA_RATE: 0.099,          // 초과분 분리과세(지방소득세 포함)
    GENERAL_RATE: 0.154,      // 이자·배당 원천징수(지방소득세 포함)
    ISA_ANNUAL_LIMIT: 2000,   // 만원, 연 납입한도
    ISA_TOTAL_LIMIT: 10000,   // 만원, 총 납입한도
    HEALTH_RATE: 0.0719,      // 2026년 건강보험료율
    LTC_RATE: 0.009448,       // 2026년 장기요양보험료율
    FIN_INCOME_TAX: 2000,     // 만원, 금융소득종합과세 기준
    FIN_INCOME_HEALTH: 1000,  // 만원, 건보료 소득 반영 기준
    DEPENDENT_LIMIT: 2000,    // 만원, 피부양자 합산소득 기준
    PROPERTY_LOW: 5.4,        // 억원, 재산 과세표준 기준(소득 1,000만원)
    PROPERTY_HIGH: 9          // 억원, 재산 과세표준 기준(소득 무관)
  };

  /* ---------------- 숫자·표시 유틸 ---------------- */
  var nf0 = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 0 });
  var nf1 = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 1 });

  function fmt0(v) { return nf0.format(Math.round(v || 0)); }
  function fmt1(v) { return nf1.format(v || 0); }
  function won(manwon) { return fmt0((manwon || 0) * 10000) + '원'; }
  function man(manwon) { return fmt0(manwon) + '만원'; }
  function pct(v) { return fmt1(v) + '%'; }

  function sum3(a) { return (a[0] || 0) + (a[1] || 0) + (a[2] || 0); }
  function weighted3(a) {
    return (a[0] || 0) * CONST.PERIOD_RATES[0] +
           (a[1] || 0) * CONST.PERIOD_RATES[1] +
           (a[2] || 0) * CONST.PERIOD_RATES[2];
  }

  /* =========================================================
     ① RIA 양도세 절세 계산
     input: { sales:[3], gains:[3], netBuys:[3] }  (단위: 만원)
     ========================================================= */
  function calcRIA(input) {
    var sales = input.sales || [0, 0, 0];
    var gains = input.gains || [0, 0, 0];
    var net = input.netBuys || [0, 0, 0];

    var totalSales = sum3(sales);
    var totalGain = sum3(gains);
    var salesWeighted = weighted3(sales);
    var gainWeighted = weighted3(gains);

    var deductionBefore = Math.max(0, gainWeighted);

    var rawRatio = salesWeighted > 0 ? 1 - (weighted3(net) / salesWeighted) : 0;
    var ratio = Math.max(0, Math.min(1, rawRatio));
    var ratioLimited = rawRatio < 0 || rawRatio > 1;

    var deduction = deductionBefore * ratio;
    var taxableBase = Math.max(0, totalGain - CONST.BASIC_DEDUCTION - deduction);
    var tax = taxableBase * CONST.CAPITAL_GAINS_RATE;

    var noRiaBase = Math.max(0, totalGain - CONST.BASIC_DEDUCTION);
    var noRiaTax = noRiaBase * CONST.CAPITAL_GAINS_RATE;

    var saved = Math.max(0, noRiaTax - tax);

    return {
      totalSales: totalSales,
      totalGain: totalGain,
      salesWeighted: salesWeighted,
      netWeighted: weighted3(net),
      deductionBefore: deductionBefore,
      ratio: ratio,
      ratioLimited: ratioLimited,
      deduction: deduction,
      basicDeduction: CONST.BASIC_DEDUCTION,
      taxableBase: taxableBase,
      tax: tax,
      noRiaTax: noRiaTax,
      saved: saved,
      effectiveRate: totalGain > 0 ? (tax / totalGain) * 100 : 0,
      overLimit: totalSales > CONST.RIA_LIMIT
    };
  }

  /* =========================================================
     ② ISA vs 일반계좌
     input: { principal(만원), rate(%), years, taxableShare(%) }
     ========================================================= */
  function calcISA(input) {
    var principal = Math.max(0, input.principal || 0);
    var rate = (input.rate || 0) / 100;
    var years = Math.max(1, input.years || 1);
    var share = Math.max(0, Math.min(100, input.taxableShare == null ? 100 : input.taxableShare)) / 100;

    // 연 복리 가정, 만기 일괄 과세
    var gross = principal * Math.pow(1 + rate, years);
    var profit = Math.max(0, gross - principal);
    var taxableProfit = profit * share; // ISA에서도 국내주식 매매차익은 비과세

    function isaVariant(allowance) {
      var tax = Math.max(0, taxableProfit - allowance) * CONST.ISA_RATE;
      var afterProfit = profit - tax;
      var afterValue = principal + afterProfit;
      return {
        allowance: allowance,
        profit: profit,
        taxableProfit: taxableProfit,
        tax: tax,
        afterProfit: afterProfit,
        afterValue: afterValue,
        netReturn: principal > 0 ? (Math.pow(afterValue / principal, 1 / years) - 1) * 100 : 0
      };
    }

    var generalTax = taxableProfit * CONST.GENERAL_RATE;
    var general = {
      allowance: 0,
      profit: profit,
      taxableProfit: taxableProfit,
      tax: generalTax,
      afterProfit: profit - generalTax,
      afterValue: principal + profit - generalTax,
      netReturn: principal > 0 ? (Math.pow((principal + profit - generalTax) / principal, 1 / years) - 1) * 100 : 0
    };

    var generalIsa = isaVariant(200);
    var lowIncomeIsa = isaVariant(400);

    var contributionCap = Math.min(CONST.ISA_TOTAL_LIMIT, CONST.ISA_ANNUAL_LIMIT * years);

    return {
      principal: principal,
      years: years,
      gross: gross,
      profit: profit,
      taxableProfit: taxableProfit,
      generalIsa: generalIsa,
      lowIncomeIsa: lowIncomeIsa,
      general: general,
      saving200: Math.max(0, general.tax - generalIsa.tax),
      saving400: Math.max(0, general.tax - lowIncomeIsa.tax),
      contributionCap: contributionCap,
      overCap: principal > contributionCap,
      annualFinancialIncome: principal * rate * share, // 첫해 기준 금융소득 추정(만원)
      icaRisk: principal * rate * share > CONST.FIN_INCOME_TAX
    };
  }

  /* =========================================================
     ③ 금융소득 & 건보료
     input: { interest, dividend, other(만원), type, property(억원) }
     ========================================================= */
  function calcHealth(input) {
    var interest = Math.max(0, input.interest || 0);
    var dividend = Math.max(0, input.dividend || 0);
    var other = Math.max(0, input.other || 0);
    var property = Math.max(0, input.property || 0);
    var type = input.type || 'region';

    var fin = interest + dividend;
    var reflected = fin > CONST.FIN_INCOME_HEALTH ? fin : 0; // 1,000만원 초과 시 전액 반영
    var dependentIncome = other + reflected;

    // 지역가입자: 금융소득 반영분에 대한 월 보험료(증가분)
    var monthlyHealth = (reflected / 12) * CONST.HEALTH_RATE;
    var monthlyLtc = monthlyHealth * (CONST.LTC_RATE / CONST.HEALTH_RATE);
    var monthlyTotal = monthlyHealth + monthlyLtc;

    // 직장가입자: 보수 외 소득 2,000만원 초과분
    var workerExcess = Math.max(0, fin - CONST.FIN_INCOME_TAX);
    var workerMonthly = (workerExcess / 12) * CONST.HEALTH_RATE;
    var workerMonthlyTotal = workerMonthly * (1 + CONST.LTC_RATE / CONST.HEALTH_RATE);

    // 피부양자 자격
    var depReasons = [];
    if (dependentIncome > CONST.DEPENDENT_LIMIT) {
      depReasons.push('합산소득 ' + man(dependentIncome) + ' (기준 2,000만원 초과)');
    }
    if (property > CONST.PROPERTY_HIGH) {
      depReasons.push('재산세 과세표준 ' + property + '억원 (9억원 초과)');
    } else if (property > CONST.PROPERTY_LOW && dependentIncome > CONST.FIN_INCOME_HEALTH) {
      depReasons.push('재산 5.4억원 초과 + 소득 1,000만원 초과');
    }
    var dependentLost = depReasons.length > 0;

    // 피부양자 탈락 시 지역가입자 소득분(금융소득 기준, 재산분 별도)
    var depMonthlyHealth = (reflected / 12) * CONST.HEALTH_RATE;
    var depMonthlyTotal = depMonthlyHealth * (1 + CONST.LTC_RATE / CONST.HEALTH_RATE);

    return {
      fin: fin,
      reflected: reflected,
      dependentIncome: dependentIncome,
      type: type,
      monthlyHealth: monthlyHealth,
      monthlyLtc: monthlyLtc,
      monthlyTotal: monthlyTotal,
      annualTotal: monthlyTotal * 12,
      workerExcess: workerExcess,
      workerMonthly: workerMonthly,
      workerMonthlyTotal: workerMonthlyTotal,
      workerAnnualTotal: workerMonthlyTotal * 12,
      dependentLost: dependentLost,
      depReasons: depReasons,
      depMonthlyTotal: depMonthlyTotal,
      ica: fin > CONST.FIN_INCOME_TAX,
      icaExcess: Math.max(0, fin - CONST.FIN_INCOME_TAX),
      healthReflected: reflected > 0,
      property: property
    };
  }

  /* =========================================================
     브라우저 UI
     ========================================================= */
  function init() {
    var doc = document;

    function el(id) { return doc.getElementById(id); }
    function num(id) {
      var node = el(id);
      if (!node) return 0;
      var v = parseFloat(String(node.value).replace(/,/g, ''));
      return isFinite(v) ? v : 0;
    }
    function setText(id, text) {
      var node = el(id);
      if (node) node.textContent = text;
    }
    function show(node, visible) {
      if (!node) return;
      node.classList.toggle('hidden', !visible);
    }

    /* ---------- 테마 ---------- */
    var themeBtn = el('theme-toggle');
    var rootEl = doc.documentElement;
    function applyTheme(theme, persist) {
      rootEl.setAttribute('data-theme', theme);
      if (themeBtn) themeBtn.setAttribute('aria-pressed', theme === 'light' ? 'true' : 'false');
      if (persist) {
        try { localStorage.setItem('theme', theme); } catch (e) { /* 무시 */ }
      }
    }
    if (themeBtn) {
      themeBtn.addEventListener('click', function () {
        applyTheme(rootEl.getAttribute('data-theme') === 'light' ? 'dark' : 'light', true);
      });
    }
    applyTheme(rootEl.getAttribute('data-theme') || 'dark', false);
    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-color-scheme: light)');
      var onChange = function (e) {
        var saved = null;
        try { saved = localStorage.getItem('theme'); } catch (err) { /* 무시 */ }
        if (!saved) applyTheme(e.matches ? 'light' : 'dark', false);
      };
      if (mq.addEventListener) mq.addEventListener('change', onChange);
      else if (mq.addListener) mq.addListener(onChange);
    }

    /* ---------- 탭 ---------- */
    var tabs = Array.prototype.slice.call(doc.querySelectorAll('.tab'));
    function activateTab(name, focus) {
      tabs.forEach(function (tab) {
        var active = tab.getAttribute('data-tab') === name;
        tab.classList.toggle('is-active', active);
        tab.setAttribute('aria-selected', active ? 'true' : 'false');
        tab.setAttribute('tabindex', active ? '0' : '-1');
        var panel = el('panel-' + tab.getAttribute('data-tab'));
        if (panel) {
          panel.hidden = !active;
          panel.classList.toggle('is-active', active);
        }
        if (active && focus) tab.focus();
      });
    }
    tabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        activateTab(tab.getAttribute('data-tab'), false);
      });
      tab.addEventListener('keydown', function (e) {
        var idx = tabs.indexOf(tab);
        var next = null;
        if (e.key === 'ArrowRight') next = tabs[(idx + 1) % tabs.length];
        else if (e.key === 'ArrowLeft') next = tabs[(idx - 1 + tabs.length) % tabs.length];
        else if (e.key === 'Home') next = tabs[0];
        else if (e.key === 'End') next = tabs[tabs.length - 1];
        if (next) {
          e.preventDefault();
          activateTab(next.getAttribute('data-tab'), true);
        }
      });
    });

    /* ---------- 공통 렌더 도구 ---------- */
    function renderBars(container, items) {
      if (!container) return;
      var max = 1;
      items.forEach(function (i) { if (i.value > max) max = i.value; });
      container.innerHTML = items.map(function (i) {
        var width = Math.max(0, Math.min(100, (i.value / max) * 100));
        return '<div class="bar-row">' +
          '<div class="bar-head"><span>' + i.label + '</span>' +
          '<span class="bar-val">' + i.display + '</span></div>' +
          '<div class="bar-track"><div class="bar-fill ' + (i.tone || 'neutral') + '" style="width:' + width.toFixed(2) + '%"></div></div>' +
          '</div>';
      }).join('');
    }

    function renderBadges(container, badges) {
      if (!container) return;
      container.innerHTML = badges.map(function (b) {
        return '<span class="badge ' + b.tone + '">' + b.text + '</span>';
      }).join('');
    }

    /* =====================================================
       ① RIA
       ===================================================== */
    var riaSplit = el('ria-split');
    var riaNetToggle = el('ria-net-toggle');

    function readRIA() {
      var sales = [0, 0, 0];
      var gains = [0, 0, 0];
      var net = [0, 0, 0];

      if (riaSplit && riaSplit.checked) {
        for (var i = 0; i < 3; i++) {
          sales[i] = Math.max(0, num('ria-sales-' + i));
          gains[i] = Math.max(0, num('ria-gain-' + i));
        }
      } else {
        var p = parseInt(el('ria-period').value, 10) || 0;
        sales[p] = Math.max(0, num('ria-sales'));
        gains[p] = Math.max(0, num('ria-gain'));
      }

      if (riaNetToggle && riaNetToggle.checked) {
        var np = parseInt(el('ria-net-period').value, 10) || 0;
        net[np] = num('ria-net');
      }
      return { sales: sales, gains: gains, netBuys: net };
    }

    function renderRIA() {
      var input = readRIA();
      var r = calcRIA(input);

      setText('ria-saved', won(r.saved));
      var sub = 'RIA 없이 ' + won(r.noRiaTax) + ' → RIA 적용 ' + won(r.tax) +
        ' · 실효세율 ' + pct(r.effectiveRate);
      setText('ria-saved-sub', sub);

      renderBars(el('ria-bars'), [
        { label: '일반 매도 (RIA 미적용)', value: r.noRiaTax, display: won(r.noRiaTax), tone: 'bad' },
        { label: 'RIA 적용 매도', value: r.tax, display: won(r.tax), tone: 'good' }
      ]);

      var badges = [];
      var activeRate = riaSplit && riaSplit.checked ? null : CONST.PERIOD_RATES[parseInt(el('ria-period').value, 10) || 0];
      if (activeRate !== null) {
        badges.push({ tone: 'info', text: '공제율 ' + Math.round(activeRate * 100) + '%' });
      } else {
        badges.push({ tone: 'info', text: '기간별 가중 계산' });
      }
      if (r.netWeighted === 0) {
        badges.push({ tone: 'ok', text: '조정비율 100% · 타 계좌 순매수 없음' });
      } else if (r.ratio <= 0) {
        badges.push({ tone: 'danger', text: '조정비율 0% · 공제 없음' });
      } else {
        badges.push({ tone: 'warn', text: '조정비율 ' + pct(r.ratio * 100) });
      }
      if (r.overLimit) {
        badges.push({ tone: 'danger', text: '납입한도 5,000만원 초과' });
      }
      if (r.totalGain <= 0) {
        badges.push({ tone: 'info', text: '양도차익 없음 → 세액 0원' });
      }
      renderBadges(el('ria-badges'), badges);

      var rows = '';
      function row(label, value, cls) {
        return '<tr' + (cls ? ' class="' + cls + '"' : '') + '><th scope="row">' + label + '</th><td class="num">' + value + '</td></tr>';
      }
      rows += row('RIA 내 매도금액', man(r.totalSales));
      if (riaSplit && riaSplit.checked) {
        rows += row('기간 가중 매도금액', man(r.salesWeighted));
      }
      rows += row('양도소득금액', man(r.totalGain));
      rows += row('조정 전 공제액 (양도소득금액 × 공제율)', man(r.deductionBefore));
      rows += row('조정비율', pct(r.ratio * 100));
      rows += row('최종 공제액', man(r.deduction));
      rows += row('양도소득 기본공제', man(r.basicDeduction));
      rows += row('과세표준', man(r.taxableBase));
      rows += row('예상 양도소득세 (22%)', won(r.tax), 'total-row');
      rows += row('RIA 없이 낼 세액', won(r.noRiaTax));
      rows += row('절세액', won(r.saved), 'total-row');
      el('ria-table').innerHTML = rows;

      var notes = [];
      notes.push('RIA 공제액은 기본공제 전 양도소득금액을 기준으로 계산한 뒤 마지막에 차감합니다. 22%는 소득세 20% + 지방소득세 2%입니다.');
      if (r.overLimit) {
        notes.push('<strong>매도금액이 1인 합산 한도 5,000만원을 넘습니다.</strong> 초과분은 혜택 대상이 아니므로 5,000만원 이내 금액으로 나눠 다시 계산해 확인하세요.');
      }
      if (r.ratioLimited && r.ratio <= 0) {
        notes.push('<strong>타 계좌 해외상품 순매수금액이 매도금액보다 큽니다.</strong> 조정비율이 0으로 계산되어 RIA 공제 혜택이 없습니다.');
      }
      if (r.ratioLimited && r.ratio >= 1 && r.netWeighted < 0) {
        notes.push('타 계좌에서 순매도한 금액은 순매수금액을 줄여 조정비율을 100%로 유지합니다(최대 100%).');
      }
      if (r.totalGain > r.totalSales) {
        notes.push('양도차익이 매도금액보다 큽니다. 취득금액·필요경비를 다시 확인하세요.');
      }
      notes.push('2025년 12월 23일 이전 보유 해외주식을 RIA로 입고해 매도한 경우에만 적용되며, 납입일부터 1년 내 인출하면 감면이 전부 취소됩니다. 2026년 12월 31일까지 양도분 한정 제도입니다.');
      notes.push('세율 22%는 과세표준 규모와 관계없이 적용한 단순 가정입니다. 과세표준이 매우 큰 경우 실제로는 기본세율(6~45%)이 적용됩니다.');
      el('ria-note').innerHTML = notes.join(' ');

      show(el('ria-split-fields'), riaSplit && riaSplit.checked);
      show(el('ria-net-fields'), riaNetToggle && riaNetToggle.checked);
    }

    ['ria-sales', 'ria-gain', 'ria-net', 'ria-sales-0', 'ria-sales-1', 'ria-sales-2', 'ria-gain-0', 'ria-gain-1', 'ria-gain-2']
      .forEach(function (id) {
        var node = el(id);
        if (node) node.addEventListener('input', renderRIA);
      });
    ['ria-period', 'ria-net-period'].forEach(function (id) {
      var node = el(id);
      if (node) node.addEventListener('change', renderRIA);
    });
    [riaSplit, riaNetToggle].forEach(function (node) {
      if (node) node.addEventListener('change', renderRIA);
    });
    var resetRia = el('reset-ria');
    if (resetRia) {
      resetRia.addEventListener('click', function () {
        el('ria-sales').value = '5000';
        el('ria-gain').value = '1500';
        el('ria-period').value = '0';
        riaSplit.checked = false;
        riaNetToggle.checked = false;
        el('ria-net').value = '0';
        el('ria-net-period').value = '0';
        [0, 1, 2].forEach(function (i) {
          el('ria-sales-' + i).value = '0';
          el('ria-gain-' + i).value = '0';
        });
        renderRIA();
      });
    }

    /* =====================================================
       ② ISA
       ===================================================== */
    function readISA() {
      return {
        principal: Math.max(0, num('isa-principal')),
        rate: num('isa-rate'),
        years: parseInt(el('isa-years').value, 10) || 1,
        type: parseInt(el('isa-type').value, 10) || 200,
        taxableShare: Math.max(0, Math.min(100, num('isa-taxable')))
      };
    }

    function renderISA() {
      var input = readISA();
      var r = calcISA(input);
      var selected = input.type === 400 ? r.lowIncomeIsa : r.generalIsa;
      var selectedName = input.type === 400 ? '서민형·농어민형 ISA' : '일반형 ISA';

      setText('isa-hero-label', '세후 수익 (' + selectedName + ')');
      setText('isa-after', won(selected.afterProfit));
      setText('isa-sub',
        '원금 ' + man(r.principal) + ' → 세후 총액 ' + man(selected.afterValue) +
        ' · 세후 연 ' + pct(selected.netReturn) + ' · 일반계좌 대비 ' + won(Math.max(0, r.general.tax - selected.tax)) + ' 절세'
      );

      renderBars(el('isa-bars'), [
        { label: 'ISA 서민형 (비과세 400만원)', value: r.lowIncomeIsa.afterProfit, display: won(r.lowIncomeIsa.afterProfit), tone: 'good' },
        { label: 'ISA 일반형 (비과세 200만원)', value: r.generalIsa.afterProfit, display: won(r.generalIsa.afterProfit), tone: 'neutral' },
        { label: '일반계좌 (15.4% 과세)', value: r.general.afterProfit, display: won(r.general.afterProfit), tone: 'bad' }
      ]);

      var badges = [];
      badges.push({ tone: 'info', text: '비과세 ' + man(selected.allowance) + ' · 초과분 9.9%' });
      badges.push({
        tone: r.icaRisk ? 'warn' : 'info',
        text: '일반계좌 연 금융소득 약 ' + man(r.annualFinancialIncome) + ' (종합과세 기준 2,000만원)'
      });
      if (r.overCap) {
        badges.push({ tone: 'warn', text: '납입한도 초과 (최대 ' + man(r.contributionCap) + ')' });
      }
      if (input.years < 3) {
        badges.push({ tone: 'warn', text: '3년 미만 해지 시 혜택 추징' });
      }
      renderBadges(el('isa-badges'), badges);

      function cell(v) { return '<td class="num">' + v + '</td>'; }
      var rows = '';
      rows += '<tr><th scope="row">비과세 한도</th>' + cell(man(200)) + cell(man(400)) + cell('0원') + '</tr>';
      rows += '<tr><th scope="row">세전 순이익</th>' + cell(won(r.profit)) + cell(won(r.profit)) + cell(won(r.profit)) + '</tr>';
      rows += '<tr><th scope="row">과세대상 수익</th>' + cell(won(r.taxableProfit)) + cell(won(r.taxableProfit)) + cell(won(r.taxableProfit)) + '</tr>';
      rows += '<tr><th scope="row">세금</th>' + cell(won(r.generalIsa.tax)) + cell(won(r.lowIncomeIsa.tax)) + cell(won(r.general.tax)) + '</tr>';
      rows += '<tr class="total-row"><th scope="row">세후 수익</th>' + cell(won(r.generalIsa.afterProfit)) + cell(won(r.lowIncomeIsa.afterProfit)) + cell(won(r.general.afterProfit)) + '</tr>';
      rows += '<tr><th scope="row">세후 연수익률</th>' + cell(pct(r.generalIsa.netReturn)) + cell(pct(r.lowIncomeIsa.netReturn)) + cell(pct(r.general.netReturn)) + '</tr>';
      rows += '<tr><th scope="row">세후 총액</th>' + cell(man(r.generalIsa.afterValue)) + cell(man(r.lowIncomeIsa.afterValue)) + cell(man(r.general.afterValue)) + '</tr>';
      el('isa-table').innerHTML = rows;

      var notes = [];
      notes.push('연 복리로 운용하고 만기에 한 번 과세한다고 가정했습니다. 일반계좌는 배당·이자에 매년 과세되어 실제로는 재투자 복리가 조금 줄어듭니다.');
      notes.push('국내 상장주식 매매차익은 일반계좌에서도 비과세이므로, 과세대상 수익 비중을 낮추면 두 계좌의 차이가 줄어듭니다.');
      if (r.overCap) {
        notes.push('<strong>납입한도(연 2,000만원·총 1억원)를 넘습니다.</strong> ' + input.years + '년 기준 최대 ' + man(r.contributionCap) + '까지 넣을 수 있습니다.');
      }
      if (r.icaRisk) {
        notes.push('일반계좌 기준 연 금융소득이 2,000만원을 넘을 수 있습니다. 이 경우 종합과세(6~45%)와 건보료 부담이 더해지고, ISA는 분리과세라 합산되지 않습니다. 다만 ISA는 직전 3년 중 금융소득종합과세 대상이었으면 가입할 수 없습니다.');
      }
      el('isa-note').innerHTML = notes.join(' ');
    }

    ['isa-principal', 'isa-rate', 'isa-taxable'].forEach(function (id) {
      var node = el(id);
      if (node) node.addEventListener('input', renderISA);
    });
    ['isa-years', 'isa-type'].forEach(function (id) {
      var node = el(id);
      if (node) node.addEventListener('change', renderISA);
    });
    var resetIsa = el('reset-isa');
    if (resetIsa) {
      resetIsa.addEventListener('click', function () {
        el('isa-principal').value = '5000';
        el('isa-rate').value = '6';
        el('isa-years').value = '5';
        el('isa-type').value = '200';
        el('isa-taxable').value = '100';
        renderISA();
      });
    }

    /* =====================================================
       ③ 금융소득·건보료
       ===================================================== */
    function readHealth() {
      return {
        interest: Math.max(0, num('hc-interest')),
        dividend: Math.max(0, num('hc-dividend')),
        other: Math.max(0, num('hc-other')),
        type: el('hc-type').value,
        property: Math.max(0, num('hc-property'))
      };
    }

    function setMeter(fillId, valueId, value, limit, unitText) {
      var fill = el(fillId);
      var label = el(valueId);
      var ratio = limit > 0 ? (value / limit) * 100 : 0;
      if (fill) {
        fill.style.width = Math.max(0, Math.min(100, ratio)) + '%';
        fill.classList.toggle('over', ratio > 100);
      }
      if (label) {
        label.textContent = fmt1(value) + unitText + ' / ' + fmt0(limit) + unitText;
      }
    }

    function renderHealth() {
      var input = readHealth();
      var r = calcHealth(input);

      if (input.type === 'dependent') {
        if (r.dependentLost) {
          setText('hc-hero-label', '피부양자 자격 상실 — 지역가입자 전환');
          setText('hc-hero-value', '월 ' + won(r.depMonthlyTotal));
          setText('hc-hero-sub', '금융소득 반영분 소득보험료 기준입니다. 재산·연금 소득분은 별도로 더해집니다.');
        } else {
          setText('hc-hero-label', '피부양자 자격');
          setText('hc-hero-value', '유지 가능');
          setText('hc-hero-sub', '합산소득 ' + man(r.dependentIncome) + ' / 기준 2,000만원 · 금융소득은 1,000만원 초과분부터 전액 합산');
        }
      } else if (input.type === 'worker') {
        setText('hc-hero-label', '소득월액보험료 (월, 보수 외 소득)');
        setText('hc-hero-value', won(r.workerMonthlyTotal));
        setText('hc-hero-sub',
          r.workerExcess > 0
            ? '보수 외 소득 ' + man(r.fin) + ' 중 2,000만원 초과분 ' + man(r.workerExcess) + ' 기준 · 연 ' + won(r.workerAnnualTotal)
            : '보수 외 소득이 2,000만원 이하여서 추가 보험료가 없습니다.'
        );
      } else {
        setText('hc-hero-label', '금융소득으로 늘어나는 월 보험료');
        setText('hc-hero-value', won(r.monthlyTotal));
        setText('hc-hero-sub', r.reflected > 0
          ? '건강보험료 ' + won(r.monthlyHealth) + ' + 장기요양 ' + won(r.monthlyLtc) +
            ' · 연 ' + won(r.annualTotal) + ' (2026년 요율 7.19%)'
          : '이자·배당이 1,000만원을 넘지 않아 보험료 소득에 반영되지 않습니다.'
        );
      }

      setMeter('hc-meter-fin-fill', 'hc-meter-fin-val', r.fin, 2000, '만원');
      setMeter('hc-meter-hi-fill', 'hc-meter-hi-val', r.fin, 1000, '만원');
      setMeter('hc-meter-dep-fill', 'hc-meter-dep-val', r.dependentIncome, 2000, '만원');

      var badges = [];
      if (r.ica) {
        badges.push({ tone: 'danger', text: '금융소득종합과세 대상 · 초과 ' + man(r.icaExcess) });
      } else {
        badges.push({ tone: 'ok', text: '금융소득종합과세 대상 아님' });
      }
      if (r.healthReflected) {
        badges.push({
          tone: 'warn',
          text: input.type === 'dependent'
            ? '금융소득 1,000만원 초과 → 합산소득에 전액 포함'
            : '건보료 소득 반영 (이자·배당 전액)'
        });
      } else {
        badges.push({ tone: 'ok', text: '건보료 소득 반영 없음 (1,000만원 이하)' });
      }
      if (input.type === 'dependent') {
        badges.push(r.dependentLost
          ? { tone: 'danger', text: '피부양자 탈락' }
          : { tone: 'ok', text: '피부양자 유지 가능' });
      }
      if (r.property > 0) {
        badges.push({ tone: 'info', text: '재산 과세표준 ' + fmt1(r.property) + '억원 반영' });
      }
      renderBadges(el('hc-badges'), badges);

      function row(label, value, cls) {
        return '<tr' + (cls ? ' class="' + cls + '"' : '') + '><th scope="row">' + label + '</th><td class="num">' + value + '</td></tr>';
      }
      var rows = '';
      rows += row('이자소득', man(input.interest));
      rows += row('배당소득', man(input.dividend));
      rows += row('금융소득 합계', man(r.fin), 'total-row');
      rows += row('금융소득종합과세 기준', '2,000만원');
      var reflectedLabel = input.type === 'dependent' ? '피부양자 합산 반영액' : '건보료 소득 반영액';
      rows += row(reflectedLabel, won(r.reflected) + (r.healthReflected ? ' (전액)' : ' (반영 없음)'));
      rows += row('건강보험료율 (2026)', '7.19% + 장기요양 0.9448%');

      if (input.type === 'worker') {
        rows += row('보수 외 소득 초과분', man(r.workerExcess));
        rows += row('월 소득월액보험료', won(r.workerMonthlyTotal), 'total-row');
        rows += row('연간 추가 부담', won(r.workerAnnualTotal), 'total-row');
      } else if (input.type === 'dependent') {
        rows += row('피부양자 합산소득', man(r.dependentIncome));
        rows += row('금융소득 합산', man(r.reflected) + ' (1,000만원 초과 시 전액)');
        rows += row('자격 판정', r.dependentLost ? '상실' : '유지', 'total-row');
        if (r.dependentLost) {
          rows += row('지역가입자 전환 시 월 보험료(소득분)', won(r.depMonthlyTotal));
        }
      } else {
        rows += row('월 보험료 증가 (건강보험)', won(r.monthlyHealth));
        rows += row('월 보험료 증가 (장기요양)', won(r.monthlyLtc));
        rows += row('월 합계', won(r.monthlyTotal), 'total-row');
        rows += row('연간 합계', won(r.annualTotal), 'total-row');
      }
      el('hc-table').innerHTML = rows;

      var notes = [];
      if (r.ica) {
        notes.push('<strong>금융소득종합과세 대상입니다.</strong> 2,000만원 초과분이 다른 소득과 합산되어 6~45% 기본세율로 과세되며, 원천징수된 15.4%는 기납부세액으로 차감됩니다. 배당소득에는 배당세액공제가 적용됩니다.');
      }
      if (r.healthReflected) {
        notes.push(input.type === 'dependent'
          ? '이자·배당이 1,000만원을 넘어 금액 전액이 피부양자 합산소득에 포함됩니다. 1,000만원 이하일 때는 합산되지 않으므로, 경계선에서는 1원 차이로 자격이 갈릴 수 있습니다.'
          : '이자·배당이 1,000만원을 넘어 금액 전액이 건보료 소득에 반영됩니다. 1,000만원 이하일 때는 반영되지 않으므로, 경계선에서는 1원 차이로 부담이 크게 달라질 수 있습니다.');
      }
      if (input.type === 'dependent' && r.dependentLost) {
        notes.push('피부양자 탈락 사유: ' + r.depReasons.join(', ') + '. 지역가입자로 전환되면 소득·재산·자동차를 기준으로 보험료가 매겨지며, 배우자 등 다른 피부양자도 함께 자격을 잃을 수 있습니다.');
      }
      if (input.type === 'region') {
        notes.push('표시된 금액은 금융소득 반영분만 계산한 증가액입니다. 기존에 내던 최저보험료·재산보험료는 별도이며, 실제 고지는 다음 해 11월분부터 적용됩니다(2026년 소득 → 2027년 11월).');
      }
      if (input.type === 'worker') {
        notes.push('직장가입자는 입력한 금융소득만 보수 외 소득으로 계산했습니다. 임대·사업 등 다른 보수 외 소득이 있으면 합산해 다시 확인하세요.');
      }
      notes.push('2026년 건강보험료율 7.19%, 장기요양보험료율 0.9448% 기준입니다. ISA 등 비과세 요건을 갖춘 상품의 수익은 건보료 산정에서 제외됩니다.');
      el('hc-note').innerHTML = notes.join(' ');
    }

    ['hc-interest', 'hc-dividend', 'hc-other', 'hc-property'].forEach(function (id) {
      var node = el(id);
      if (node) node.addEventListener('input', renderHealth);
    });
    var hcType = el('hc-type');
    if (hcType) hcType.addEventListener('change', renderHealth);
    var resetHealth = el('reset-health');
    if (resetHealth) {
      resetHealth.addEventListener('click', function () {
        el('hc-interest').value = '400';
        el('hc-dividend').value = '700';
        el('hc-other').value = '0';
        el('hc-property').value = '0';
        el('hc-type').value = 'region';
        renderHealth();
      });
    }

    /* ---------- 초기 렌더 ---------- */
    renderRIA();
    renderISA();
    renderHealth();
  }

  /* ---------------- 내보내기 ---------------- */
  var api = {
    CONST: CONST,
    calcRIA: calcRIA,
    calcISA: calcISA,
    calcHealth: calcHealth
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (typeof window !== 'undefined') window.JeolseCalc = api;
  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', init);
    } else {
      init();
    }
  }
})();
