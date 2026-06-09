import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule, Routes } from '@angular/router';
import { SharedModule } from '../../components/shared.module';
import { FormulariosListComponent } from './formularios-list.component';
import { FormularioDesignerComponent } from './formulario-designer.component';

const routes: Routes = [
  { path: '', component: FormulariosListComponent },
  { path: 'crear', component: FormularioDesignerComponent },
  { path: ':id/editar', component: FormularioDesignerComponent }
];

@NgModule({
  declarations: [FormulariosListComponent, FormularioDesignerComponent],
  imports: [
    CommonModule,
    FormsModule,
    SharedModule,
    RouterModule.forChild(routes)
  ]
})
export class FormulariosModule {}
