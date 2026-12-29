'use strict';
(() => {
  const $ = (id) => document.getElementById(id);
  const state = { fixtures: [], packet: null, busy: false, sandbox: false, recordedIds: [] };
  const setText = (id, value) => { $(id).textContent = value == null ? '' : String(value); };
  const readable = (value) => typeof value === 'string' ? value : JSON.stringify(value, null, 2);
  function status(message) { setText('status', message); }
  function fail(error) { setText('error', error.message || 'The request could not be completed.'); $('error').hidden = false; }
  const selectedMode = () => document.querySelector('input[name="mode"]:checked').value;
  const hasRecording = () => state.recordedIds.includes($('fixture').value);
  const unsupportedRecord = () => selectedMode() === 'recorded' && !hasRecording();
  function updateRecordedNote() {
    setText('recorded-note', hasRecording() ? 'Recorded prior Meta response — no API call.' : 'No recorded Meta proof for this fixture. Choose an available recorded case or use authored replay.');
  }
  function busy(value, verifying = false) {
    state.busy = value;
    $('preview').disabled = !state.fixtures.length || unsupportedRecord();
    if (value) $('preview').setAttribute('aria-disabled', 'true');
    else $('preview').removeAttribute('aria-disabled');
    $('fixture').disabled = value || !state.fixtures.length;
    document.querySelectorAll('input[name="mode"]').forEach((input) => { input.disabled = value || input.value === 'live'; });
    // Keep focus on Verify during its own request. The click handler
    // checks state.busy before submitting another verification.
    $('verify').disabled = (value && !verifying) || !state.sandbox || !state.packet || !state.packet.policy.accepted;
    if (verifying) $('verify').setAttribute('aria-disabled', 'true');
    else $('verify').removeAttribute('aria-disabled');
    document.querySelector('.review').setAttribute('aria-busy', String(value));
    setText('preview', value ? 'Working…' : 'Review this repair ↗');
  }
  async function request(url, body) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 90000);
    try {
      const response = await fetch(url, { method: body ? 'POST' : 'GET', headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined, signal: controller.signal });
      let result;
      try {
        result = await response.json();
      } catch (error) {
        if (error.name === 'AbortError') throw error;
        if (response.ok) throw new Error('The server returned an unreadable response.');
        // An expired packet still needs a new preview even if the error body is empty.
      }
      if (!response.ok) {
        const error = new Error(typeof result?.detail === 'string' && result.detail.trim() ? result.detail : 'Request rejected. Check the selected case and server configuration.');
        error.status = response.status;
        throw error;
      }
      return result;
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('The request timed out. No successful verification is assumed.');
      throw error;
    } finally { clearTimeout(timer); }
  }
  function badge(id, label, kind) { setText(id, label); $(id).className = `badge ${kind}`; }
  function railStage(name, state, detail, kind) {
    setText(`rail-${name}-state`, state);
    setText(`rail-${name}-detail`, detail);
    $(`rail-${name}`).className = `decision-step ${kind}`;
  }
  function renderDecisionRail(packet, recorded) {
    railStage('evidence', 'SANITIZED', 'Synthetic fixture evidence is untrusted text; no repository upload is accepted.', 'neutral');
    if (packet.mode === 'recorded') {
      railStage('source', 'RECORDED', 'Prior Meta response loaded from the pinned local artifact. No API call.', 'neutral');
    } else if (packet.mode === 'replay') {
      railStage('source', 'AUTHORED REPLAY', 'Deterministic synthetic proposal; not model-generated.', 'neutral');
    } else {
      railStage('source', 'LIVE RESPONSE', 'A live response remains only a proposal; policy and execution are separate.', 'pending');
    }
    if (packet.policy.accepted) {
      railStage('policy', 'ACCEPTED', 'The independent patch policy accepted this change. That is not a test pass.', 'good');
    } else {
      railStage('policy', 'REJECTED', 'The independent patch policy rejected this change. Execution is prohibited.', 'bad');
    }
    const verification = packet.verification || {};
    if (!packet.policy.accepted) {
      railStage('execution', 'BLOCKED — NOT EXECUTED', 'A policy rejection blocks execution before a sandbox can start.', 'bad');
    } else if (verification.status === 'verified') {
      railStage('execution', 'VERIFIED', verification.reason || 'The isolated verifier recorded this session result.', 'good');
    } else if (verification.status === 'unavailable') {
      railStage('execution', 'UNAVAILABLE — NOT RUN', verification.reason || 'The isolated sandbox is unavailable; no code ran.', 'pending');
    } else if (verification.status === 'not_run') {
      const history = recorded && recorded.previous_verification && recorded.previous_verification.status === 'verified';
      railStage('execution', 'NOT RUN', history ? 'No code has been executed in this session. Historical Docker result before=1 → after=0 is separate.' : 'No code has been executed in this session.', 'pending');
    } else {
      railStage('execution', String(verification.status).replaceAll('_', ' ').toUpperCase(), verification.reason || 'No execution proof was provided.', 'bad');
    }
  }
  function render(packet, expectedId = null) {
    // Check the entire display contract before replacing the last usable review.
    const text = value => typeof value === 'string' && value.trim().length > 0;
    const strings = values => Array.isArray(values) && values.every(text);
    const proof = packet?.recorded_proof;
    const result = packet?.verification;
    // Previews never run code. Only a current failed-before / passed-after
    // result from the verifier can support a verified badge.
    const validResult = expectedId === null
      ? result?.status === 'not_run'
      : packet?.policy?.accepted === true && (
        ['unavailable', 'unverified'].includes(result?.status) ||
        (result?.status === 'verified' && result.before?.exit_code === 1 && result.after?.exit_code === 0 &&
          !('error' in result.before) && !('error' in result.after))
      );
    if (!text(packet?.id) || (expectedId !== null && packet.id !== expectedId) ||
        packet.fixture?.id !== $('fixture').value || !text(packet.fixture.title) ||
        packet.mode !== selectedMode() || !text(packet.provenance) ||
        !Array.isArray(packet.evidence) || !packet.evidence.length ||
        !packet.evidence.every(line => text(line?.id) && typeof line.text === 'string') ||
        !text(packet.proposal?.diagnosis) || !strings(packet.proposal.evidence_ids) ||
        typeof packet.policy?.accepted !== 'boolean' || !strings(packet.policy.reasons) ||
        typeof packet.policy.diff !== 'string' || !validResult ||
        (packet.mode === 'recorded' && (!text(proof?.model) || !text(proof.artifact_sha256) || !text(proof.proposal_sha256)))) {
      throw new Error('The response is incomplete or belongs to a different review. Please retry.');
    }
    const id = encodeURIComponent(packet.id);
    state.packet = packet;
    $('empty').hidden = true; $('results').hidden = false;
    setText('case-title', packet.fixture.title);
    $('holdout').hidden = !packet.fixture.holdout;
    badge('source-badge', packet.mode === 'live' ? 'LIVE META RESPONSE' : packet.mode === 'recorded' ? 'RECORDED META PROOF' : 'AUTHORED REPLAY', packet.mode === 'live' ? 'pending' : 'neutral');
    setText('provenance-title', packet.mode === 'live' ? 'Live inference · independently checked' : packet.mode === 'recorded' ? 'Recorded prior Meta response — no API call' : 'Authored replay · not model-generated');
    setText('provenance', readable(packet.provenance));
    const recorded = packet.mode === 'recorded' && packet.recorded_proof;
    renderDecisionRail(packet, recorded);
    $('recorded-summary-panel').hidden = !recorded;
    $('recorded-details').hidden = !recorded;
    setText('recorded-summary', recorded ? `Model: ${recorded.model}
Artifact SHA-256: ${recorded.artifact_sha256}
Proposal SHA-256: ${recorded.proposal_sha256}` : '');
    setText('recorded-record', recorded ? readable(recorded) : '');
    $('evidence').replaceChildren();
    (packet.evidence || []).forEach((line) => {
      const row = document.createElement('div'); row.className = 'evidence-row';
      const id = document.createElement('span'); id.className = 'line-id'; id.textContent = line.id;
      const text = document.createElement('span'); text.className = 'line-text'; text.textContent = line.text;
      row.append(id, text); $('evidence').append(row);
    });
    setText('diagnosis', packet.proposal.diagnosis);
    $('citations').replaceChildren();
    (packet.proposal.evidence_ids || []).forEach((id) => { const chip = document.createElement('span'); chip.className = 'citation'; chip.textContent = `Evidence ${id}`; $('citations').append(chip); });
    setText('diff', packet.policy.diff || 'No displayable diff. Review the policy result below.');
    badge('policy-badge', packet.policy.accepted ? 'ACCEPTED' : 'REJECTED', packet.policy.accepted ? 'good' : 'bad');
    setText('policy-description', packet.policy.accepted ? 'The change fits the independent patch policy. Correctness still requires isolated tests.' : 'The change did not meet policy. Execution is blocked.');
    $('policy-reasons').replaceChildren();
    (packet.policy.reasons || []).forEach((reason) => { const li = document.createElement('li'); li.textContent = reason; $('policy-reasons').append(li); });
    const verification = packet.verification || { status: 'not_run', reason: 'Verification has not run.' };
    const verified = verification.status === 'verified';
    const failed = ['failed', 'rejected'].includes(verification.status);
    badge('verification-badge', String(verification.status).replaceAll('_', ' ').toUpperCase(), verified ? 'good' : failed ? 'bad' : 'pending');
    setText('verification-reason', !state.sandbox && verification.status === 'not_run' ? 'Preview only: the isolated sandbox is disabled. No tests have run in this review, and fresh verification is unavailable.' : verification.reason || 'No execution proof was provided.');
    setText('verify', verified ? 'Run verification again →' : 'Run isolated verification →');
    $('execution-details').hidden = !verification.before && !verification.after;
    setText('execution-record', readable({ before: verification.before || null, after: verification.after || null }));
    setText('metrics', readable({ metrics: packet.metrics || {}, integrity: packet.integrity || {} }));
    const checkerSupportsPacket = verification.status === 'not_run' && ['recorded', 'replay'].includes(packet.mode);
    setText('packet-checker-note', checkerSupportsPacket
      ? 'Offline packet checker supports this unexecuted preview JSON only.'
      : 'This packet records a current verification attempt. It remains downloadable, but the offline packet checker intentionally supports unexecuted previews only.');
    document.querySelector('.downloads').hidden = false;
    $('download-md').href = `/api/packet/${id}?format=markdown`;
    $('download-json').href = `/api/packet/${id}?format=json`;
    busy(false);
  }
  function fixtureDetail() {
    const fixture = state.fixtures.find((item) => item.id === $('fixture').value);
    setText('fixture-detail', fixture ? `${fixture.category === 'adversarial' ? 'Adversarial case · tests the safety boundary' : 'Repairable case · tests the repair workflow'}${fixture.holdout ? ' · Excluded from default evaluation' : ''}` : '');
  }
  function resetSelection() {
    state.packet = null;
    $('results').hidden = true; $('empty').hidden = false; $('error').hidden = true;
    $('download-md').removeAttribute('href'); $('download-json').removeAttribute('href');
    setText('packet-checker-note', 'Offline packet checker accepts unexecuted preview JSON only.');
    badge('source-badge', 'AWAITING CASE', 'neutral');
    status('Selection changed. Review this case to load a new packet; no previous result is shown.');
  }
  $('fixture').addEventListener('change', () => { resetSelection(); fixtureDetail(); updateRecordedNote(); busy(state.busy); });
  document.querySelectorAll('input[name="mode"]').forEach((input) => input.addEventListener('change', () => {
    document.querySelectorAll('.mode-option').forEach((label) => label.classList.toggle('selected', label.querySelector('input').checked));
    resetSelection(); updateRecordedNote(); busy(state.busy);
  }));
  $('preview-form').addEventListener('submit', async (event) => {
    event.preventDefault(); if (state.busy || unsupportedRecord()) return;
    $('error').hidden = true; busy(true); status('Preparing sanitized evidence and checking the proposed patch…');
    try {
      const packet = await request('/api/preview', { fixture_id: $('fixture').value, mode: selectedMode() });
      render(packet);
      // A successful preview starts a new review. Retrying verification keeps the reader's place.
      $('evidence').scrollTo(0, 0);
      $('diff').scrollTo(0, 0);
      status('Review packet ready. Read the policy and execution results separately.');
    } catch (error) { fail(error); status('Preview did not complete. Any displayed packet is from the previous successful request.'); }
    finally { busy(false); }
  });
  function verificationWithoutResult(label, message) {
    badge('verification-badge', label, 'pending');
    railStage('execution', label, message, 'pending');
    setText('verification-reason', message);
    setText('verify', 'Run isolated verification →');
    $('execution-details').hidden = true;
    setText('execution-record', '');
    // A retry updates the same packet on the server. Its download can
    // differ from the last response even if this request never returns.
    document.querySelector('.downloads').hidden = true;
    $('download-md').removeAttribute('href');
    $('download-json').removeAttribute('href');
    setText('packet-checker-note', 'Downloads resume after a verification response or a new preview.');
  }
  // Space and pointer clicks can finish after the response clears busy.
  // Block the original press without moving focus or delaying a fresh retry.
  for (const button of [$('preview'), $('verify')]) {
    button.addEventListener('keydown', (event) => {
      if ((event.key === ' ' || event.key === 'Enter') && (state.busy || event.repeat)) {
        event.preventDefault();
      }
    });
    let pointerStartedBusy = false;
    button.addEventListener('pointerdown', () => { pointerStartedBusy = state.busy; });
    button.addEventListener('click', (event) => {
      if (event.detail > 0 && pointerStartedBusy) event.preventDefault();
    });
  }
  $('verify').addEventListener('click', async (event) => {
    if (event.defaultPrevented) return;
    if (state.busy || !state.sandbox || !state.packet || !state.packet.policy.accepted) return;
    $('error').hidden = true; busy(true, true); status('Requesting isolated before-and-after verification…');
    verificationWithoutResult('PENDING', 'Waiting for the current verification result.');
    try {
      const proposalId = state.packet.id;
      render(await request('/api/verify', { proposal_id: proposalId }), proposalId);
      status('Verification request completed. See the recorded execution status below.');
    }
    catch (error) {
      if (error.status === 404) {
        // The in-memory packet is gone. Retrying its ID cannot restore it.
        state.packet = null;
        const message = 'This packet is no longer available. Select Review this repair to load a new preview.';
        verificationWithoutResult('EXPIRED', message);
        setText('packet-checker-note', 'Downloads resume after a new preview.');
        status(message);
        if (document.activeElement === $('verify')) $('preview').focus();
      } else {
        verificationWithoutResult('UNKNOWN', 'No result was received for this attempt. Retry or load a new preview.');
        status('Verification request failed. No new execution result is assumed.');
      }
      fail(error);
    }
    finally { busy(false); }
  });
  // Disable mode changes until a usable case list loads so resetSelection cannot hide a load error.
  const modes = document.querySelector('#preview-form fieldset');
  modes.disabled = true;
  request('/api/fixtures').then((data) => {
    // Require a nonblank label and a unique, nonblank ID for each case.
    const named = value => typeof value === 'string' && value.trim().length > 0;
    if (!Array.isArray(data?.fixtures) ||
        !data.fixtures.every(item => named(item?.id) && named(item.title)) ||
        new Set(data.fixtures.map(item => item.id)).size !== data.fixtures.length) {
      throw new Error('The case list could not be read.');
    }
    if (!data.fixtures.length) {
      $('fixture').replaceChildren(new Option('No cases available', ''));
      status('No fixtures are available. Check the server configuration.');
      return;
    }
    state.fixtures = data.fixtures; state.sandbox = data.sandbox_enabled === true;
    state.recordedIds = Array.isArray(data.recorded_fixture_ids) ? data.recorded_fixture_ids : [];
    setText('sandbox-note', state.sandbox ? 'Sandbox requested by the operator. Runtime readiness is checked on each run; no host fallback.' : 'Preview only: isolated sandbox is disabled. Verification is unavailable; no code will run.');
    $('fixture').replaceChildren();
    state.fixtures.forEach((fixture) => { const option = document.createElement('option'); option.value = fixture.id; option.textContent = `${fixture.title}${state.recordedIds.includes(fixture.id) ? ' · recorded Meta available' : ''}${fixture.holdout ? ' · holdout' : ''}`; $('fixture').append(option); });
    fixtureDetail(); updateRecordedNote(); busy(false);
    modes.disabled = false;
  }).catch((error) => {
    $('fixture').replaceChildren(new Option('Cases unavailable', ''));
    fail(error);
    status('Cases could not be loaded. Reload after the server is available.');
  });
})();
