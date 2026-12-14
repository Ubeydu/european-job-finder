<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;

class DatabaseSeeder extends Seeder
{
    /**
     * Seed the application's database.
     *
     * No seeders in V1 — listings/organizations/locations are populated
     * by ImportImagineData (web/app/Console/Commands/ImportImagineData.php)
     * from the JSONL pipeline outputs, driven by bin/refresh.sh.
     */
    public function run(): void
    {
        //
    }
}
