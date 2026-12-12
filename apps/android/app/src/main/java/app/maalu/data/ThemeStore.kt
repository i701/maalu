package app.maalu.data

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.appearance by preferencesDataStore("maalu_appearance")
private val MODE = stringPreferencesKey("theme_mode")
private val TIMELINE = booleanPreferencesKey("transactions_timeline")

enum class ThemeMode(val label: String) { System("System"), Light("Light"), Dark("Dark") }

/** How the app looks, saved on this device only: light, dark or whatever the phone is set to, and how Transactions is drawn. */
class ThemeStore(private val context: Context) {
    val mode: Flow<ThemeMode> = context.appearance.data.map { p ->
        ThemeMode.entries.firstOrNull { it.name == p[MODE] } ?: ThemeMode.System
    }

    suspend fun save(mode: ThemeMode) {
        context.appearance.edit { it[MODE] = mode.name }
    }

    /** Transactions as one day on a timeline instead of every day in a list (iOS's Settings > Transactions > View). */
    val timeline: Flow<Boolean> = context.appearance.data.map { it[TIMELINE] ?: false }

    suspend fun saveTimeline(on: Boolean) {
        context.appearance.edit { it[TIMELINE] = on }
    }
}
