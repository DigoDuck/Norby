import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";

import { aiApi } from "@/api/ai";
import { dashboardApi } from "@/api/dashboard";
import { goalsApi } from "@/api/goals";
import { transactionsApi } from "@/api/transactions";
import { walletsApi } from "@/api/wallets";
import { useAuthStore } from "@/store/authStore";
import Dashboard from "./Dashboard";

vi.mock("@/api/ai", () => ({ aiApi: { getInsight: vi.fn() } }));
vi.mock("@/api/dashboard", () => ({ dashboardApi: { summary: vi.fn() } }));
vi.mock("@/api/goals", () => ({ goalsApi: { list: vi.fn() } }));
vi.mock("@/api/transactions", () => ({ transactionsApi: { list: vi.fn() } }));
vi.mock("@/api/wallets", () => ({ walletsApi: { list: vi.fn() } }));

// O `plan` do UserResponse inteiro (ADR 0002): os dois booleanos mandam, o
// resto é exibição.
const FREE = {
  ai_allowed: false,
  wallet_cap_applies: true,
  premium_until: null,
  ai_trial_ends_at: null,
  subscription_status: null,
  cancel_at_period_end: false,
};
const PREMIUM = {
  ai_allowed: true,
  wallet_cap_applies: false,
  premium_until: "2026-10-25T00:00:00Z",
  ai_trial_ends_at: null,
  subscription_status: "active",
  cancel_at_period_end: false,
};

// Decimal chega do FastAPI como string.
const resumo = (receita, despesa, extra = {}) => ({
  data: {
    month_income: receita,
    month_expenses: despesa,
    cash_flow: [],
    top_categories: [],
    ...extra,
  },
});

// Recusa do /ai/insight para quem não pode gerar (CONTEXT.md).
const recusaIa = () =>
  Promise.reject(
    Object.assign(new Error("403"), {
      response: { status: 403, data: { detail: { code: "AI_REQUIRES_PREMIUM" } } },
    }),
  );

function renderDashboard({ plan = FREE } = {}) {
  useAuthStore.getState().login("access", { name: "Alice", email: "alice@test.com", plan });
  render(
    <MemoryRouter>
      <Dashboard />
    </MemoryRouter>,
  );
}

describe("Dashboard, KPIs do mês", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    walletsApi.list.mockResolvedValue({
      data: [{ id: "w1", name: "Nubank", balance: "27096.50", bank: "nubank" }],
    });
    transactionsApi.list.mockResolvedValue({ data: [], headers: {} });
    goalsApi.list.mockResolvedValue({ data: [] });
    aiApi.getInsight.mockImplementation(recusaIa);
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("a taxa de poupança mostra quanto da receita sobrou no mês", async () => {
    // 6.200 de receita, 2.914 de despesa: sobram 3.286, 53% da receita.
    dashboardApi.summary.mockResolvedValue(resumo("6200.00", "2914.00"));

    renderDashboard();

    const tile = await screen.findByRole("group", { name: "Taxa de poupança" });
    expect(within(tile).getByText("53%")).toBeInTheDocument();
  });

  it("sem receita no mês, a taxa de poupança não inventa porcentagem", async () => {
    // Gastou 300 sem receber nada: não existe "quanto da receita sobrou".
    dashboardApi.summary.mockResolvedValue(resumo("0.00", "300.00"));

    renderDashboard();

    const tile = await screen.findByRole("group", { name: "Taxa de poupança" });
    expect(within(tile).queryByText(/%/)).not.toBeInTheDocument();
    expect(within(tile).getByText("sem receita no mês")).toBeInTheDocument();
  });

  it("quem gastou mais do que recebeu vê a taxa negativa com o sinal de menos", async () => {
    // 5.000 de receita, 6.000 de despesa: faltaram 1.000, 20% da receita.
    // U+2212, o mesmo menos dos valores em reais (formatBRL).
    dashboardApi.summary.mockResolvedValue(resumo("5000.00", "6000.00"));

    renderDashboard();

    const tile = await screen.findByRole("group", { name: "Taxa de poupança" });
    expect(within(tile).getByText("−20%")).toBeInTheDocument();
  });

  it("um déficit que arredonda para zero não mostra '−0%'", async () => {
    // 1.000 de receita, 1.003 de despesa: faltaram 3, −0,3%. Na tela vira
    // 0%, e zero não tem sinal.
    dashboardApi.summary.mockResolvedValue(resumo("1000.00", "1003.00"));

    renderDashboard();

    const tile = await screen.findByRole("group", { name: "Taxa de poupança" });
    expect(within(tile).getByText("0%")).toBeInTheDocument();
  });
});

describe("Dashboard, Score financeiro", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    walletsApi.list.mockResolvedValue({
      data: [{ id: "w1", name: "Nubank", balance: "27096.50", bank: "nubank" }],
    });
    transactionsApi.list.mockResolvedValue({ data: [], headers: {} });
    goalsApi.list.mockResolvedValue({ data: [] });
    dashboardApi.summary.mockResolvedValue(resumo("6200.00", "2914.00"));
  });

  it("premium vê o Score junto do saldo", async () => {
    aiApi.getInsight.mockResolvedValue({
      data: {
        score: 72,
        summary_text: "Você está no caminho certo | Moradia pesa 34% das despesas",
        suggested_action: null,
        error: null,
      },
    });

    renderDashboard({ plan: PREMIUM });

    const saldo = await screen.findByRole("region", { name: "Saldo total" });
    // A Leitura chega por fora do painel: o Score aparece quando ela resolve.
    expect(await within(saldo).findByText("72")).toBeInTheDocument();
    expect(within(saldo).getByText("Score financeiro")).toBeInTheDocument();
  });

  it("a Leitura lenta não segura o painel: saldo aparece e o card pulsa", async () => {
    // O Gemini pode levar segundos; a promessa que nunca resolve simula isso.
    aiApi.getInsight.mockReturnValue(new Promise(() => {}));

    renderDashboard({ plan: PREMIUM });

    await screen.findByRole("region", { name: "Saldo total" });
    expect(screen.getByText("Carregando a leitura da Norby")).toBeInTheDocument();
    expect(screen.queryByText(/Adicione transações/)).not.toBeInTheDocument();
  });

  it("'Tentar de novo' busca a Leitura outra vez, não só o painel", async () => {
    walletsApi.list.mockRejectedValueOnce(new Error("rede"));
    aiApi.getInsight.mockResolvedValue({
      data: { score: 72, summary_text: "Você está no caminho certo", suggested_action: null, error: null },
    });
    aiApi.getInsight.mockRejectedValueOnce(new Error("rede"));

    renderDashboard({ plan: PREMIUM });
    fireEvent.click(await screen.findByRole("button", { name: /Tentar de novo/ }));

    expect(await screen.findByText("Você está no caminho certo")).toBeInTheDocument();
  });

  it("free não vê Score em lugar nenhum da tela", async () => {
    aiApi.getInsight.mockImplementation(recusaIa);

    renderDashboard({ plan: FREE });

    await screen.findByRole("region", { name: "Saldo total" });
    expect(screen.queryByText(/score/i)).not.toBeInTheDocument();
  });

  it("premium com a IA fora do ar não vê um Score zerado", async () => {
    // Degradação graciosa do /ai/insight: 200 com score nulo e `error`.
    // Math.round(null) daria 0, um Score que a pessoa não tirou.
    aiApi.getInsight.mockResolvedValue({
      data: { score: null, summary_text: "", suggested_action: null, error: "IA indisponível" },
    });

    renderDashboard({ plan: PREMIUM });

    await screen.findByRole("region", { name: "Saldo total" });
    expect(screen.queryByText(/score/i)).not.toBeInTheDocument();
    // O motivo aparece no card, em vez de um quadro vazio.
    expect(await screen.findByText("IA indisponível")).toBeInTheDocument();
  });
});

describe("Dashboard, onde vai seu dinheiro", () => {
  const lancamento = (id, type, amount, category, description, date) => ({
    id,
    wallet_id: "w1",
    type,
    amount,
    category,
    description,
    date,
    created_at: `${date}T12:00:00Z`,
  });
  const SETEMBRO = [
    lancamento("s1", "INCOME", "9000.00", "Salário", "Salário", "2026-09-01"),
    lancamento("s2", "EXPENSE", "980.00", "Moradia", "Aluguel", "2026-09-05"),
    lancamento("s3", "EXPENSE", "120.00", "Alimentação", "Mercado", "2026-09-10"),
  ];
  const AGOSTO = [lancamento("a1", "EXPENSE", "5000.00", "Compras", "Notebook", "2026-08-20")];

  beforeEach(() => {
    vi.clearAllMocks();
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 8, 25, 12));
    walletsApi.list.mockResolvedValue({
      data: [{ id: "w1", name: "Nubank", balance: "7900.00", bank: "nubank" }],
    });
    goalsApi.list.mockResolvedValue({ data: [] });
    aiApi.getInsight.mockImplementation(recusaIa);
    dashboardApi.summary.mockResolvedValue(
      resumo("9000.00", "1100.00", {
        top_categories: [
          { category: "Moradia", total: "980.00" },
          { category: "Alimentação", total: "120.00" },
        ],
      }),
    );
    transactionsApi.list.mockImplementation(({ month } = {}) =>
      Promise.resolve({
        data: month === 9 ? SETEMBRO : month === 8 ? AGOSTO : [],
        headers: {},
      }),
    );
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("o maior lançamento é a maior DESPESA do mês corrente", async () => {
    // O salário (9.000, receita) e o notebook (5.000, agosto) são maiores,
    // mas nenhum é despesa deste mês: o certo é o aluguel.
    renderDashboard();

    const maior = (await screen.findByText("Maior lançamento")).parentElement;
    expect(within(maior).getByText("R$ 980,00")).toBeInTheDocument();
    expect(within(maior).getByText("Aluguel")).toBeInTheDocument();
  });
});

// Mostra para onde a página navegou: rota e query string.
function Destino() {
  const { pathname, search } = useLocation();
  return <p>{`destino: ${pathname}${search}`}</p>;
}

describe("Dashboard, busca no topo", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.getState().login("access", { name: "Alice", email: "alice@test.com", plan: FREE });
    walletsApi.list.mockResolvedValue({ data: [] });
    transactionsApi.list.mockResolvedValue({ data: [], headers: {} });
    goalsApi.list.mockResolvedValue({ data: [] });
    aiApi.getInsight.mockImplementation(recusaIa);
    dashboardApi.summary.mockResolvedValue(resumo("0.00", "0.00"));
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Routes>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/transactions" element={<Destino />} />
        </Routes>
      </MemoryRouter>,
    );
  });

  it("Enter na busca abre o Extrato filtrado pelo termo", async () => {
    const busca = await screen.findByRole("searchbox", { name: "Buscar lançamentos" });

    fireEvent.change(busca, { target: { value: "mercado" } });
    // O submit sai do <form>, como no navegador: disparado no <input>, o
    // React 19 tenta montar FormData(input) e o Vitest acusa erro não tratado.
    fireEvent.submit(screen.getByRole("search"));

    expect(await screen.findByText("destino: /transactions?q=mercado")).toBeInTheDocument();
  });
  it.each([
    ["vazia", "   "],
    ["de uma letra", "m"],
  ])("busca %s não sai do Dashboard", async (_, termo) => {
    // O Extrato só busca a partir de 2 caracteres: levar a pessoa para lá
    // mostraria a lista inteira com o termo no campo, como se nada achasse.
    const busca = await screen.findByRole("searchbox", { name: "Buscar lançamentos" });

    fireEvent.change(busca, { target: { value: termo } });
    // O submit sai do <form>, como no navegador: disparado no <input>, o
    // React 19 tenta montar FormData(input) e o Vitest acusa erro não tratado.
    fireEvent.submit(screen.getByRole("search"));

    expect(screen.queryByText(/^destino:/)).not.toBeInTheDocument();
    expect(screen.getByRole("searchbox", { name: "Buscar lançamentos" })).toBeInTheDocument();
  });
  it.each([
    ["Ctrl K", { ctrlKey: true }],
    ["Cmd K", { metaKey: true }],
  ])("%s põe o foco na busca no lugar do atalho do navegador", async (_, tecla) => {
    const busca = await screen.findByRole("searchbox", { name: "Buscar lançamentos" });

    // fireEvent devolve false quando alguém chamou preventDefault: sem isso o
    // Chrome e o Firefox mandam o foco para a barra de endereço.
    const naoCancelado = fireEvent.keyDown(window, { key: "k", ...tecla });

    expect(naoCancelado).toBe(false);
    expect(busca).toHaveFocus();
  });
});

describe("Dashboard, convites do Premium", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    walletsApi.list.mockResolvedValue({ data: [] });
    transactionsApi.list.mockResolvedValue({ data: [], headers: {} });
    goalsApi.list.mockResolvedValue({ data: [] });
    dashboardApi.summary.mockResolvedValue(resumo("0.00", "0.00"));
    aiApi.getInsight.mockImplementation(recusaIa);
  });

  it("free vê um convite só, o do card da Leitura, onde o recurso mora", async () => {
    // Eram três na mesma tela (botão do topo, card da Leitura e o cartão da
    // barra lateral): insistência, não informação.
    renderDashboard({ plan: FREE });

    await screen.findByRole("region", { name: "Saldo total" });
    expect(screen.queryByRole("button", { name: /IA no plano Premium/ })).not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Conhecer o plano Premium" })).toHaveLength(1);
  });
  it("free não pede a leitura da IA: a resposta seria sempre uma recusa", async () => {
    // O backend recusa /ai/insight para quem não tem IA (AI_REQUIRES_PREMIUM).
    // Pedir mesmo assim só gerava um 403 por visita ao Dashboard.
    renderDashboard({ plan: FREE });

    await screen.findByRole("region", { name: "Saldo total" });
    expect(aiApi.getInsight).not.toHaveBeenCalled();
  });
});

// Cartão guarda a fatura como saldo negativo (ADR 0005). No Dashboard ele tem
// de ler igual à tela de Carteiras: "fatura" e o valor sem sinal de menos.
describe("Dashboard, cartão de crédito", () => {
  const CONTA = { id: "a1", name: "Conta corrente", balance: "3000.00", bank: "itau", kind: "ACCOUNT" };
  const CARTAO = { id: "c1", name: "Cartão Nubank", balance: "-1200.50", bank: "nubank", kind: "CREDIT_CARD" };

  beforeEach(() => {
    vi.clearAllMocks();
    walletsApi.list.mockResolvedValue({ data: [CONTA, CARTAO] });
    transactionsApi.list.mockResolvedValue({ data: [], headers: {} });
    goalsApi.list.mockResolvedValue({ data: [] });
    dashboardApi.summary.mockResolvedValue(resumo("0", "0"));
    aiApi.getInsight.mockImplementation(recusaIa);
  });

  async function escolherCarteira(nome) {
    fireEvent.click(await screen.findByRole("combobox", { name: "Carteira" }));
    const opcao = await screen.findByRole("option", { name: nome });
    fireEvent.mouseMove(opcao);
    fireEvent.click(opcao);
  }

  it("na lista de carteiras, o cartão mostra a fatura sem sinal de menos", async () => {
    renderDashboard();

    const linha = (await screen.findByText("Cartão Nubank")).closest("li");
    expect(linha).toHaveTextContent(/fatura/i);
    expect(linha).toHaveTextContent("R$ 1.200,50");
    expect(linha).not.toHaveTextContent("−");
  });

  it("cartão com saldo positivo aparece como crédito", async () => {
    walletsApi.list.mockResolvedValue({ data: [CONTA, { ...CARTAO, balance: "30.00" }] });
    renderDashboard();

    const linha = (await screen.findByText("Cartão Nubank")).closest("li");
    expect(linha).toHaveTextContent(/crédito/i);
    expect(linha).toHaveTextContent("R$ 30,00");
  });

  it("filtrando o cartão, o título vira fatura atual e o valor perde o sinal", async () => {
    renderDashboard();
    await escolherCarteira("Cartão Nubank");

    const titulo = await screen.findByRole("heading", { name: "Fatura atual" });
    const card = titulo.closest("section");
    expect(card).toHaveTextContent("R$ 1.200,50");
    expect(card).not.toHaveTextContent("−");
  });

  it("todas as carteiras continua somando o patrimônio, com a dívida descontada", async () => {
    renderDashboard();

    const card = await screen.findByRole("region", { name: "Saldo total" });
    // 3.000 na conta menos 1.200,50 de fatura.
    expect(card).toHaveTextContent("R$ 1.799,50");
  });
});
