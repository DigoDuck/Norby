import { useEffect } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { recurringApi } from "@/api/recurring";
import { accountApi } from "@/api/account";
import { authApi } from "@/api/auth";
import { useAuthStore } from "@/store/authStore";
import { avisoNoAr, FIM_DO_APP, FIM_DOS_DADOS } from "@/lib/encerramento";
import Sidebar from "./Sidebar";
import MobileNav from "./MobileNav";

export default function AppLayout() {
  const { pathname } = useLocation();
  const user = useAuthStore((s) => s.user);
  const photoFor = useAuthStore((s) => s.photoFor);
  const setPhoto = useAuthStore((s) => s.setPhoto);

  // Materializa recorrências vencidas ao entrar na área autenticada.
  //
  // Aqui e não no App: o App roda o efeito de boot uma vez só, com deps vazias,
  // e quando o login acontece DENTRO da SPA ele não remonta — as recorrências
  // ficariam pendentes até um reload. O AppLayout, por estar atrás do
  // ProtectedRoute, monta nos dois caminhos: boot com token persistido e login
  // na sessão. Um ponto de chamada, as duas entradas cobertas.
  useEffect(() => {
    recurringApi.run().catch(() => {});
  }, []);

  // Recarrega o usuário a cada entrada na área autenticada.
  //
  // O `user` (com o `plan` dentro) já foi gravado no localStorage e, sem
  // isto, NUNCA mais era atualizado. Hoje ele vive só em memória, mas o
  // login dentro da SPA também não passa pelo /auth/me do boot. O ADR 0002 aceitou o plano ficar velho
  // numa direção — a tela oferecer o que o backend recusa, que custa um 403
  // com mensagem clara. Mas a direção INVERSA não é aceitável e foi o que
  // aconteceu: quem já estava logado quando o paywall acendeu passava a levar
  // 403 e a tela não mostrava como resolver, porque o plano guardado dizia
  // "liberado" para sempre. Uma chamada por carga do app conserta isso.
  useEffect(() => {
    authApi
      .me()
      .then(({ data }) => useAuthStore.getState().updateUser(data))
      // Silencioso: token expirado já é tratado pelo interceptor do axios, e
      // falha de rede não pode derrubar a área autenticada inteira.
      .catch(() => {});
  }, []);

  // Baixa a foto de perfil UMA vez por versão (issue #35).
  //
  // Aqui pelo mesmo motivo das recorrências: é o ponto que monta tanto no boot
  // com token persistido quanto no login dentro da SPA. A rota é fechada, então
  // a foto não pode ser um `<img src>` — vem por axios com o token e vira data
  // URI no store, só em memória. `photoFor` é a versão que está em mãos:
  // igual à do usuário significa nada a fazer, e é o que impede um download
  // por montagem (uma recarga completa baixa de novo).
  const marca = user?.photo_updated_at ?? null;
  useEffect(() => {
    if (!marca) {
      if (photoFor) setPhoto(null, null); // foto removida em outro dispositivo
      return;
    }
    if (marca === photoFor) return;

    let vivo = true;
    accountApi
      .photo()
      .then(
        ({ data }) =>
          new Promise((resolve, reject) => {
            const leitor = new FileReader();
            leitor.onload = () => resolve(leitor.result);
            leitor.onerror = reject;
            leitor.readAsDataURL(data);
          }),
      )
      .then((dataUrl) => {
        if (vivo) setPhoto(dataUrl, marca);
      })
      // Falhar em baixar a foto não pode atrapalhar nada: a tela cai nas
      // iniciais, que é o mesmo estado de quem nunca enviou uma.
      .catch(() => {});
    return () => {
      vivo = false;
    };
  }, [marca, photoFor, setPhoto]);

  return (
    <div className="relative min-h-screen w-full overflow-hidden bg-bg-base">
      {/* Primeira parada do Tab: pula a barra lateral inteira. Invisível até
          receber foco. */}
      <a
        href="#conteudo"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-full focus:bg-content focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-bg-base"
      >
        Pular para o conteúdo
      </a>
      <div className="relative z-10 flex h-screen p-0 lg:p-[18px]">
        <Sidebar />
        <MobileNav />

        <main
          id="conteudo"
          tabIndex={-1}
          className="flex-1 overflow-y-auto px-4 pt-16 pb-4 focus:outline-none lg:px-6 lg:pt-5 lg:pb-5"
        >
          {/* Fora do /ai: o chat ocupa a altura toda da tela, e a faixa
              empurraria o campo de mensagem para baixo da dobra. */}
          {avisoNoAr() && pathname !== "/ai" && (
            <p
              role="note"
              className="mb-4 rounded-xl border border-accent/20 bg-accent/10 p-3 text-sm text-content"
            >
              <strong className="font-semibold">O Norby sai do ar em {FIM_DO_APP}.</strong>{" "}
              <Link to="/settings?aba=privacidade" className="text-accent underline underline-offset-2">
                Exporte seus dados
              </Link>{" "}
              antes disso. Em {FIM_DOS_DADOS} todas as contas serão apagadas.
            </p>
          )}

          {/* key pela rota: cada troca de página entra com o fade curto. */}
          <div key={pathname} className="motion-page">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
