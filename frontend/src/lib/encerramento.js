// Datas do encerramento, num lugar só: a faixa do app, o login, os Termos e a
// Privacidade leem daqui, e data divergente entre eles é informação errada.
export const FIM_DO_CADASTRO = "11/01/2027";
export const FIM_DO_APP = "22/02/2027";
export const FIM_DOS_PEDIDOS = "05/03/2027";
export const FIM_DOS_DADOS = "22/03/2027";

// O mesmo dia do FIM_DO_CADASTRO, quando o e-mail de aviso sai. Pela data, e não
// pelo deploy, para a versão ir ao ar e ser testada antes de avisar alguém.
const INICIO_DO_AVISO = Date.parse("2027-01-11T00:00:00-03:00");
export const avisoNoAr = () => Date.now() >= INICIO_DO_AVISO;
