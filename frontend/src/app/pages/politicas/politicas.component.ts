import { Component, OnInit } from '@angular/core';
import { Router } from '@angular/router';
import { PoliticaService } from '../../services/politica.service';
import { PoliticaNegocio } from '../../models';

@Component({
  selector: 'app-politicas',
  templateUrl: './politicas.component.html',
  styleUrls: ['./politicas.component.css']
})
export class PoliticasComponent implements OnInit {
  politicas: PoliticaNegocio[] = [];
  cargando = false;

  constructor(
    private politicaService: PoliticaService,
    private router: Router
  ) {}

  ngOnInit(): void {
    this.cargarPoliticas();
  }

  editar(politica: PoliticaNegocio): void {
    if (politica.id) {
      this.router.navigate(['/politicas', politica.id, 'editar']);
    }
  }

  eliminar(politica: PoliticaNegocio): void {
    if (!politica.id) {
      return;
    }
    if (!confirm(`¿Eliminar la política "${politica.nombre}"?`)) {
      return;
    }
    this.politicaService.eliminarPolitica(politica.id).subscribe({
      next: () => this.cargarPoliticas(),
      error: (err) => console.error('Error al eliminar política', err)
    });
  }

  cargarPoliticas(): void {
    this.cargando = true;
    this.politicaService.listarPoliticas().subscribe({
      next: (politicas) => {
        this.politicas = politicas;
        this.cargando = false;
      },
      error: (err) => {
        console.error('Error al cargar políticas', err);
        this.cargando = false;
      }
    });
  }
}
