package com.omnitex.twinlab.data

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

/**
 * Runs [block] now and every [periodMs] while anything collects [state], and not otherwise.
 * Screens collect with collectAsStateWithLifecycle, which stops when the app goes to the
 * background, so a phone in a pocket stops polling the backend (battery, mobile data) and
 * picks up at once on return.
 */
fun CoroutineScope.pollWhileObserved(state: MutableStateFlow<*>, periodMs: Long, block: suspend () -> Unit): Job =
    launch {
        state.subscriptionCount.map { it > 0 }.distinctUntilChanged().collectLatest { observed ->
            while (observed) {
                block()
                delay(periodMs)
            }
        }
    }
