// Norby congelado (AGENTS.md, "Congelamento"): em produção não entra conta nova nem
// se vende o Premium. Aqui a tela só deixa de oferecer; quem recusa é a API, pelas
// variáveis do Railway. Em desenvolvimento fica tudo aberto, para dar para testar.
export const congelado = () => import.meta.env.PROD;
