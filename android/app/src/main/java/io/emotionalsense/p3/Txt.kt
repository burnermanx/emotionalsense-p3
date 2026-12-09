package io.emotionalsense.p3

import android.app.Application
import android.content.Context

/** The app context, for the text that is built away from an Activity (jobs, notifications, tables). It follows the system language. */
class App : Application() {
    override fun onCreate() { super.onCreate(); Txt.app = this }
}

object Txt {
    lateinit var app: Context

    fun s(id: Int, vararg a: Any): String = if (a.isEmpty()) app.getString(id) else app.getString(id, *a)
    fun n(id: Int, n: Int): String = app.resources.getQuantityString(id, n, n)
    /** "<label> (default)" */
    fun dflt(label: String): String = s(R.string.default_fmt, label)
    fun dflt(id: Int): String = dflt(s(id))
}
