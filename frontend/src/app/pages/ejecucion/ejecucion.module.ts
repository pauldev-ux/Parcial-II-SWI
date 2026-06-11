import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule } from '@angular/router';
import { SharedModule } from '../../components/shared.module';
import { EjecucionComponent } from './ejecucion.component';

@NgModule({
  declarations: [EjecucionComponent],
  imports: [
    CommonModule,
    FormsModule,
    SharedModule,
    RouterModule.forChild([
      { path: ':tramiteId', component: EjecucionComponent }
    ])
  ]
})
export class EjecucionModule {}
