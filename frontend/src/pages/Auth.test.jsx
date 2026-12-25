import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import { authApi } from "@/api/auth";
import { useAuthStore } from "@/store/authStore";
import Auth from "./Auth";

function renderAuth() {
  return render(
    <MemoryRouter>
      <Auth />
    </MemoryRouter>,
  );
}

describe("Auth", () => {
  // Data fixa: a partir de 11/01/2027 a tela fecha o cadastro sozinha, e os
  // testes dele quebrariam no calendário, não no código.
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-12-25T12:00:00-03:00"));
    useAuthStore.getState().logout();
  });
  afterEach(() => vi.useRealTimers());

  it("fecha o cadastro e avisa o encerramento a partir de 11/01/2027", () => {
    vi.setSystemTime(new Date("2027-01-11T00:00:00-03:00"));
    renderAuth();

    expect(screen.getByRole("note")).toHaveTextContent("22/02/2027");
    expect(screen.queryByRole("button", { name: "Cadastrar" })).not.toBeInTheDocument();
    // Entrar continua: é por aqui que a pessoa chega aos próprios dados.
    expect(screen.getByRole("button", { name: "Entrar" })).toHaveAttribute("type", "submit");
  });

  it("mantém o cadastro aberto até a véspera do aviso", () => {
    vi.setSystemTime(new Date("2027-01-10T23:59:59-03:00"));
    renderAuth();

    expect(screen.queryByRole("note")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cadastrar" })).toBeInTheDocument();
  });

  it("não prende no cadastro quem estava com a aba aberta desde antes do aviso", () => {
    vi.setSystemTime(new Date("2027-01-10T23:59:59-03:00"));
    renderAuth();
    vi.setSystemTime(new Date("2027-01-11T00:00:00-03:00"));

    // O toque que revela o aviso também some com o botão que voltaria a Entrar.
    fireEvent.click(screen.getByRole("button", { name: "Cadastrar" }));

    expect(screen.getByRole("note")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Entrar" })).toHaveAttribute("type", "submit");
  });

  it("mantém rótulos acessíveis e associa os erros aos campos inválidos", async () => {
    const { container } = renderAuth();

    const email = screen.getByLabelText("Email");
    const password = screen.getByLabelText("Senha");

    fireEvent.click(container.querySelector('button[type="submit"]'));

    const emailError = await screen.findByText("Email inválido");
    const passwordError = await screen.findByText("Mínimo de 8 caracteres");

    await waitFor(() => {
      expect(email).toHaveAttribute("aria-invalid", "true");
      expect(password).toHaveAttribute("aria-invalid", "true");
    });
    expect(email).toHaveAttribute("aria-describedby", emailError.id);
    expect(password).toHaveAttribute("aria-describedby", passwordError.id);
  });

  it("alterna entrada e cadastro como botões pressionáveis sem simular tabs", () => {
    renderAuth();

    const enterMode = screen
      .getAllByRole("button", { name: "Entrar" })
      .find((button) => button.type === "button");
    const registerMode = screen.getByRole("button", { name: "Cadastrar" });

    expect(screen.queryByRole("tab")).not.toBeInTheDocument();
    expect(enterMode).toHaveAttribute("aria-pressed", "true");
    expect(registerMode).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(registerMode);

    expect(enterMode).toHaveAttribute("aria-pressed", "false");
    expect(registerMode).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Seu nome")).toBeInTheDocument();
    expect(screen.getByLabelText("Confirmar senha")).toBeInTheDocument();
  });

  it("rejeita no cadastro uma senha acima de 72 bytes", async () => {
    const registerSpy = vi.spyOn(authApi, "register").mockRejectedValue({
      response: { status: 400, data: { detail: "não deveria enviar" } },
    });
    renderAuth();
    fireEvent.click(screen.getByRole("button", { name: "Cadastrar" }));

    const senhaLonga = `${"A".repeat(72)}1`;
    fireEvent.change(screen.getByLabelText("Seu nome"), {
      target: { value: "Alice" },
    });
    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "alice@test.com" },
    });
    fireEvent.change(screen.getByLabelText("Senha"), {
      target: { value: senhaLonga },
    });
    fireEvent.change(screen.getByLabelText("Confirmar senha"), {
      target: { value: senhaLonga },
    });
    fireEvent.click(screen.getByLabelText(/Li e aceito os/));
    fireEvent.click(screen.getByRole("button", { name: "Criar conta" }));

    expect(
      await screen.findByText(
        "A senha deve ter no máximo 72 bytes (acentos contam 2)",
      ),
    ).toBeInTheDocument();
    expect(registerSpy).not.toHaveBeenCalled();
  });

  it.each([
    ["desmarcada, por padrão", false],
    ["marcada", true],
  ])("envia 'manter conectado' ao entrar: caixa %s (#175)", async (_caso, marcar) => {
    // Desmarcada por padrão: sem ela, a sessão acaba 24h depois do login e o
    // cookie some com o navegador. O computador compartilhado é o caso que o
    // default protege; quem quer conforto no próprio aparelho marca.
    const login = vi.spyOn(authApi, "login").mockResolvedValue({
      data: { access_token: "tok", user: { name: "Al", email: "al@test.com" } },
    });
    const { container } = renderAuth();

    const caixa = screen.getByRole("checkbox", { name: /manter conectado/i });
    expect(caixa).not.toBeChecked();
    if (marcar) fireEvent.click(caixa);

    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "al@test.com" } });
    fireEvent.change(screen.getByLabelText("Senha"), { target: { value: "senha1234" } });
    fireEvent.click(container.querySelector('button[type="submit"]'));

    await waitFor(() =>
      expect(login).toHaveBeenCalledWith({
        email: "al@test.com",
        password: "senha1234",
        remember: marcar,
      }),
    );
    login.mockRestore();
  });

  it("leva à recuperação de senha, que deixou de ser 'em breve'", () => {
    // Este link já foi um botão desabilitado com um chip "em breve", porque a
    // rota não existia. Com o #36 ela existe, e um rótulo de estado que não
    // corresponde mais ao estado é pior que rótulo nenhum.
    render(
      <MemoryRouter>
        <Auth />
      </MemoryRouter>,
    );

    const link = screen.getByRole("link", { name: /esqueceu a senha/i });
    expect(link).toHaveAttribute("href", "/esqueci-senha");
    expect(screen.queryByText("em breve")).not.toBeInTheDocument();
  });

  it("avisa que a senha foi redefinida ao voltar do fluxo de redefinição", () => {
    // RedefinirSenha.jsx navega pra cá com esse state em vez de mostrar
    // qualquer coisa na própria tela (a sessão dela já caiu com a troca).
    render(
      <MemoryRouter initialEntries={[{ pathname: "/", state: { senhaRedefinida: true } }]}>
        <Auth />
      </MemoryRouter>,
    );

    expect(
      screen.getByText("Senha redefinida. Entre com a nova senha."),
    ).toBeInTheDocument();
  });

  it("avisa que o e-mail foi alterado ao voltar do fluxo de troca (#156)", () => {
    // Settings.jsx navega pra cá com esse state pelo mesmo motivo do
    // RedefinirSenha.jsx: o token_epoch já matou a sessão daquela aba, então
    // não há tela própria para mostrar o aviso.
    render(
      <MemoryRouter initialEntries={[{ pathname: "/", state: { emailAlterado: true } }]}>
        <Auth />
      </MemoryRouter>,
    );

    expect(
      screen.getByText("E-mail alterado. Entre com o novo endereço."),
    ).toBeInTheDocument();
  });
});
