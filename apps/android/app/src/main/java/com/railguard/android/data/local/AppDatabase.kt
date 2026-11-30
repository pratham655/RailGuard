package com.railguard.android.data.local

import androidx.room.Database
import androidx.room.RoomDatabase
import com.railguard.android.data.local.dao.JourneyDao
import com.railguard.android.data.local.entity.JourneyEntity

@Database(
    entities = [JourneyEntity::class],
    version = 1,
    exportSchema = false
)
abstract class AppDatabase : RoomDatabase() {
    abstract fun journeyDao(): JourneyDao
}
