import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';

export interface FilaReporte {
  id: string;
  referencia?: string;
  cliente?: string;
  asunto?: string;
  departamento?: string;
  estado?: string;
  prioridad?: string;
  funcionario?: string;
  politica?: string | null;
  riesgo?: string | null;
  fecha_creacion?: string;
}

export interface ReporteResultado {
  texto: string;
  fuente: 'ia' | 'local';
  ambiguo: boolean;
  mensaje?: string | null;
  criterio: { [key: string]: any };
  filtros_aplicados: string[];
  total: number;
  resultados: FilaReporte[];
  generado: string;
}

/**
 * Cliente de reportes por lenguaje natural. La traducción NL→consulta y la
 * seguridad (whitelist, validación) viven en el backend.
 */
@Injectable({
  providedIn: 'root'
})
export class ReporteService {
  private apiUrl = `${environment.apiUrl}/reportes`;

  constructor(private http: HttpClient) {}

  consultar(mensaje: string): Observable<ReporteResultado> {
    return this.http.post<ReporteResultado>(`${this.apiUrl}/consultar`, { mensaje });
  }

  interpretar(mensaje: string): Observable<any> {
    return this.http.post<any>(`${this.apiUrl}/interpretar`, { mensaje });
  }
}
