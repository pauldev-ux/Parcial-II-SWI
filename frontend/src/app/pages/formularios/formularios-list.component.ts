import { Component, OnInit } from '@angular/core';
import { Router } from '@angular/router';
import { FormularioService } from '../../services/formulario.service';
import { Formulario } from '../../models';

@Component({
  selector: 'app-formularios-list',
  templateUrl: './formularios-list.component.html',
  styleUrls: ['./formularios-list.component.css']
})
export class FormulariosListComponent implements OnInit {
  formularios: Formulario[] = [];
  cargando = false;
  error: string | null = null;

  constructor(
    private formularioService: FormularioService,
    private router: Router
  ) {}

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.cargando = true;
    this.formularioService.listarFormularios().subscribe({
      next: (data) => {
        this.formularios = data || [];
        this.cargando = false;
      },
      error: () => {
        this.error = 'Error al cargar formularios';
        this.cargando = false;
      }
    });
  }

  crear(): void {
    this.router.navigate(['/formularios/crear']);
  }

  editar(f: Formulario): void {
    if (f.id) {
      this.router.navigate(['/formularios', f.id, 'editar']);
    }
  }

  eliminar(f: Formulario): void {
    if (!f.id) { return; }
    if (!confirm(`¿Eliminar el formulario "${f.nombre}"?`)) { return; }

    this.formularioService.eliminarFormulario(f.id).subscribe({
      next: () => this.cargar(),
      error: () => (this.error = 'Error al eliminar el formulario')
    });
  }

  trackByFormulario(_: number, f: Formulario): string {
    return f.id || f.nombre;
  }
}
