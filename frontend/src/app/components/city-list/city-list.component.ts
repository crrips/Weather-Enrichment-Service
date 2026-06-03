import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { CityService } from '../../services/city.service';
import { City } from '../../models/city.model';
import { AddCityComponent } from '../add-city/add-city.component';

@Component({
  selector: 'app-city-list',
  standalone: true,
  imports: [CommonModule, AddCityComponent],
  templateUrl: './city-list.component.html',
  styleUrls: ['./city-list.component.css'],
})
export class CityListComponent implements OnInit {
  cities: City[] = [];
  loading = false;
  error: string | null = null;
  refreshingIds = new Set<number>();
  deletingIds = new Set<number>();

  constructor(private cityService: CityService) {}

  ngOnInit(): void {
    this.loadCities();
  }

  loadCities(): void {
    this.loading = true;
    this.error = null;
    this.cityService.getCities().subscribe({
      next: cities => {
        this.cities = cities;
        this.loading = false;
      },
      error: () => {
        this.error = 'Failed to load cities.';
        this.loading = false;
      },
    });
  }

  onCityAdded(city: City): void {
    this.cities = [...this.cities, city];
    setTimeout(() => this.reloadCity(city.id), 3000);
  }

  refreshWeather(city: City): void {
    this.refreshingIds.add(city.id);
    this.cityService.refreshWeather(city.id).subscribe({
      next: () => {
        setTimeout(() => {
          this.refreshingIds.delete(city.id);
          this.reloadCity(city.id);
        }, 3000);
      },
      error: () => {
        this.refreshingIds.delete(city.id);
      },
    });
  }

  private reloadCity(id: number): void {
    this.cityService.getCities().subscribe({
      next: cities => {
        const updated = cities.find(c => c.id === id);
        if (updated) {
          this.cities = this.cities.map(c => c.id === id ? updated : c);
        }
      },
    });
  }

  trackById(_index: number, city: City): number {
    return city.id;
  }

  isRefreshing(city: City): boolean {
    return this.refreshingIds.has(city.id);
  }

  deleteCity(city: City): void {
    this.deletingIds.add(city.id);
    this.cityService.deleteCity(city.id).subscribe({
      next: () => {
        this.cities = this.cities.filter(c => c.id !== city.id);
        this.deletingIds.delete(city.id);
      },
      error: () => {
        this.deletingIds.delete(city.id);
      },
    });
  }

  isDeleting(city: City): boolean {
    return this.deletingIds.has(city.id);
  }
}
