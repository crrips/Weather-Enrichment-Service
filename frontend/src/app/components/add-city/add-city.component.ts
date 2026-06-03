import { Component, EventEmitter, Output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { CityService } from '../../services/city.service';
import { City } from '../../models/city.model';

@Component({
  selector: 'app-add-city',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './add-city.component.html',
  styleUrls: ['./add-city.component.css'],
})
export class AddCityComponent {
  @Output() cityAdded = new EventEmitter<City>();

  cityName = '';
  loading = false;
  error: string | null = null;

  constructor(private cityService: CityService) {}

  submit(): void {
    const name = this.cityName.trim();
    if (!name) return;

    this.loading = true;
    this.error = null;
    this.cityService.addCity(name).subscribe({
      next: city => {
        this.cityAdded.emit(city);
        this.cityName = '';
        this.loading = false;
      },
      error: err => {
        this.error = err.error?.detail ?? 'Failed to add city.';
        this.loading = false;
      },
    });
  }
}
