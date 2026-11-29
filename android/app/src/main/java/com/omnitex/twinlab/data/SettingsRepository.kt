package com.omnitex.twinlab.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore("twinlab_settings")
private val BASE_URL = stringPreferencesKey("base_url")

/** Public backend via Cloudflare Tunnel; a URL saved in Settings overrides it. */
const val DEFAULT_BASE_URL = "https://api.omnitex.app"

class SettingsRepository(private val context: Context) {
    val baseUrl: Flow<String?> = context.dataStore.data.map { it[BASE_URL] ?: DEFAULT_BASE_URL }

    suspend fun setBaseUrl(url: String) {
        context.dataStore.edit { it[BASE_URL] = url.trim().trimEnd('/') }
    }
}
