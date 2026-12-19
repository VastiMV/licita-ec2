import { dataBr, paraApi, reais } from './financeiro.contracts';

describe('formatos do financeiro', () => {
  it('reais() formata em real', () => {
    expect(reais('1234.5').replace(/\s/g, ' ')).toBe('R$ 1.234,50');
  });

  it('dataBr() vira dd/mm/aaaa e vazio é "Data a confirmar"', () => {
    expect(dataBr('2026-03-15')).toBe('15/03/2026');
    expect(dataBr(null)).toBe('Data a confirmar');
  });

  it('paraApi() manda dois decimais', () => {
    expect(paraApi(10)).toBe('10.00');
    expect(paraApi(null)).toBe('0.00');
  });
});
