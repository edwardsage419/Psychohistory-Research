import { analyzeLocally, normalizeDecision, start } from '../../mobile/src/decision.mjs';
import { actionable, refreshIntake, resolveClaim, respond } from '../../mobile/src/decision-intake.mjs';
import { questionsFor } from '../../mobile/src/decision-plan.mjs';
import { stripText } from '../../mobile/src/core.mjs';

export function createOfflineWorkspace(sha256, freshId) {
  let state, intake, report, imported, supplements;

  function load(next, nextIntake = null) {
    state = next;
    intake = nextIntake;
    report = null;
  }

  function edit(next, nextIntake = intake) {
    const revised = normalizeDecision({ ...next, confirmed: false, revision: state.revision + 1 });
    load(revised, nextIntake && refreshIntake(revised, nextIntake));
  }

  function projection() {
    const { decision_id, revision, question, confirmed, deadline, intent, options, constraints,
      constraints_confirmed, objectives } = state;
    return { decision_id, revision, question, confirmed, deadline, intent, options, constraints,
      constraints_confirmed, objectives, summary: intake?.summary ?? null, imported, supplements,
      claims: (intake?.claims ?? []).map(claim => ({ ...claim, actionable: actionable(claim) })),
      questions: questionsFor(state), report,
    };
  }

  function updateQuantity(input) {
    const { optionId, fieldId, target, lower, upper, kind, source, horizon } = input;
    const isMeasurement = target === 'measurements';
    if (!isMeasurement && target !== 'scores') throw new Error('请选择已核对的计算字段。');
    const option = state.options.find(row => row.id === optionId);
    const field = (isMeasurement ? state.constraints : state.objectives).find(row => row.id === fieldId);
    if (!option || !field) throw new Error('请选择已核对的方案和计算字段。');
    if (kind !== 'unknown' && (!stripText(source) || (!stripText(lower) && !stripText(upper)))) {
      throw new Error('请提供数值及其依据，或明确记为未知。');
    }
    const quantity = { lower: stripText(lower) || null, upper: stripText(upper) || null,
      unit: field.unit, kind, source: stripText(source), horizon: stripText(horizon) || null };
    const updated = { ...option, [target]: { ...option[target], [field.id]: quantity } };
    edit({ ...state, options: state.options.map(row => row === option ? updated : row) });
  }

  function run(operation, input) {
    if (!state && !['start', 'import'].includes(operation)) throw new Error('请先开始或导入一项决策。');
    switch (operation) {
      case 'start': {
        const initial = start(input.text, { decisionId: freshId() });
        load(initial.state, initial.intake);
        imported = false;
        supplements = [];
        break;
      }
      case 'import': {
        if (typeof input.text !== 'string' || input.text.length > 16 * 1024 * 1024) {
          throw new Error('交换文件超过 16 MB。');
        }
        const incoming = normalizeDecision(JSON.parse(input.text));
        load(normalizeDecision({ ...incoming, decision_id: freshId(), revision: 1,
          understanding_receipt: null, confirmed: false, constraints_confirmed: false }));
        imported = true;
        supplements = [];
        break;
      }
      case 'export':
        return JSON.stringify({ ...state, confirmed: false, constraints_confirmed: false }, null, 2);
      case 'turn': {
        if (supplements.length >= 64) throw new Error('已达到本机补充上限。可以继续调整计算条件或导出草稿。');
        const next = respond(state, intake, input.text);
        edit({ ...state, constraints_confirmed: false }, next);
        supplements.push(input.text);
        break;
      }
      case 'resolve': {
        if (!intake) throw new Error('本次决策没有待核对的原文线索。');
        const next = resolveClaim(state, intake, input.id, input.action, input.correction);
        edit(next.state, next.intake);
        break;
      }
      case 'deadline':
        edit({ ...state, deadline: stripText(input.text) || null });
        break;
      case 'option': {
        const option = { id: `option_${freshId()}`, label: stripText(input.label) };
        if (state.options.some(row => row.label === option.label)) throw new Error('此方案已在草稿中。');
        edit({ ...state, options: [...state.options, option] });
        break;
      }
      case 'objective': {
        const objective = { id: `goal_${freshId()}`, label: stripText(input.label),
          unit: stripText(input.unit), direction: input.direction };
        edit({ ...state, objectives: [...state.objectives, objective] });
        break;
      }
      case 'constraint': {
        if (!stripText(input.source)) throw new Error('请填写底线依据。');
        const constraint = { id: `limit_${freshId()}`, label: stripText(input.label), unit: stripText(input.unit),
          operator: input.operator, threshold: input.threshold, source: stripText(input.source),
          horizon: stripText(input.horizon) || null };
        edit({ ...state, constraints_confirmed: false, constraints: [...state.constraints, constraint] });
        break;
      }
      case 'quantity':
        updateQuantity(input);
        break;
      case 'confirm': {
        if (input.context !== true || input.constraints !== true || (imported && input.importReview !== true)) {
          throw new Error('请明确核对当前决策资料和硬约束。');
        }
        if (intake?.claims.some(claim => claim.status === 'PROVISIONAL')) {
          throw new Error('请先逐项核对、修订或略过原文线索。');
        }
        const next = normalizeDecision({ ...state, confirmed: true, constraints_confirmed: true, revision: state.revision + 1 });
        const [missing] = questionsFor(next);
        if (missing) throw new Error(missing.prompt);
        load(next, intake && refreshIntake(next, intake));
        break;
      }
      case 'analyze': {
        if (!state.confirmed || !state.constraints_confirmed) throw new Error('计算前请核对当前决策和硬约束。');
        const result = analyzeLocally(state, sha256);
        report = { ...result, capability_contract: { ...result.capability_contract, runtime: 'OFFLINE_NATIVE' } };
        break;
      }
      case 'view':
        break;
      default:
        throw new Error('此操作尚未支持。');
    }
    return projection();
  }

  return (operation, json) => {
    try {
      return JSON.stringify({ ok: true, value: run(operation, JSON.parse(json)) });
    } catch (error) {
      return JSON.stringify({ ok: false, message: error.message });
    }
  };
}
export { readHorizon } from '../../mobile/src/decision.mjs';
export { readPortfolio } from '../../mobile/src/decision.mjs';
export { resourceGaps } from '../../mobile/src/decision.mjs';
