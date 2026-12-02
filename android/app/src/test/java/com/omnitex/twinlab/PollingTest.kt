package com.omnitex.twinlab

import com.omnitex.twinlab.data.pollWhileObserved
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class PollingTest {

    @Test
    fun pollsOnlyWhileObserved() = runTest {
        val state = MutableStateFlow(0)
        var calls = 0
        val poller = pollWhileObserved(state, 3_000) { calls++ }

        advanceTimeBy(10_000); runCurrent()
        assertEquals("no screen collecting: no polls", 0, calls)

        val screen = launch { state.collect { } }
        runCurrent()
        assertEquals("polls at once when a screen appears", 1, calls)
        advanceTimeBy(6_000); runCurrent()
        assertEquals(3, calls)

        screen.cancel()          // app backgrounded
        runCurrent()
        advanceTimeBy(30_000); runCurrent()
        assertEquals("stops when the screen goes away", 3, calls)

        val back = launch { state.collect { } }
        runCurrent()
        assertEquals("resumes immediately on return", 4, calls)

        back.cancel(); poller.cancel()
    }
}
