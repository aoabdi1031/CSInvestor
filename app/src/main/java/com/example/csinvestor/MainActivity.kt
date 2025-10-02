package com.example.csinvestor

import android.os.Bundle
import android.util.Log
import android.widget.*
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.recyclerview.widget.GridLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.bumptech.glide.Glide
import com.google.firebase.messaging.FirebaseMessaging
import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.IOException

// Data class now includes iconUrl and price
data class SkinItem(
    val id: Int,
    val name: String,
    val wear: String,
    val price: Double,
    val iconUrl: String,
    val change24h: Double
)

class MainActivity : AppCompatActivity() {

    private lateinit var watchlistRecycler: RecyclerView
    private lateinit var addButton: Button
    private lateinit var adapter: SkinAdapter
    private val watchlist = mutableListOf<SkinItem>()

    private val client = OkHttpClient()
    private val backendUrl = "HIDDEN"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        watchlistRecycler = findViewById(R.id.watchlistRecycler)
        addButton = findViewById(R.id.addButton)

        // RecyclerView grid with 2 columns
        adapter = SkinAdapter(watchlist)
        watchlistRecycler.layoutManager = GridLayoutManager(this, 2)
        watchlistRecycler.adapter = adapter

        refreshWatchlist()

        addButton.setOnClickListener {
            fetchSkins { skins ->
                val dialogLayout = LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    setPadding(32, 16, 32, 16)
                }

                val input = AutoCompleteTextView(this).apply {
                    val autoAdapter = ArrayAdapter(
                        this@MainActivity,
                        android.R.layout.simple_dropdown_item_1line,
                        skins
                    )
                    setAdapter(autoAdapter)
                    threshold = 1
                }
                dialogLayout.addView(input)

                val wearOptions = listOf(
                    "Factory New", "Minimal Wear", "Field-Tested",
                    "Well-Worn", "Battle-Scarred"
                )
                val spinner = Spinner(this).apply {
                    adapter = ArrayAdapter(
                        this@MainActivity,
                        android.R.layout.simple_spinner_dropdown_item,
                        wearOptions
                    )
                }
                dialogLayout.addView(spinner)

                AlertDialog.Builder(this)
                    .setTitle("Add Skin")
                    .setView(dialogLayout)
                    .setPositiveButton("Add") { _, _ ->
                        val selectedSkin = input.text.toString()
                        val selectedWear = spinner.selectedItem.toString()
                        if (selectedSkin.isNotBlank()) {
                            addItemToBackend(selectedSkin, selectedWear)
                        }
                    }
                    .setNegativeButton("Cancel", null)
                    .show()
            }
        }

        FirebaseMessaging.getInstance().token.addOnCompleteListener { task ->
            if (!task.isSuccessful) {
                Log.w("FCM", "Fetching FCM registration token failed", task.exception)
                return@addOnCompleteListener
            }
            Log.d("FCM", "Device token: ${task.result}")
        }
    }

    private fun fetchSkins(callback: (List<String>) -> Unit) {
        val request = Request.Builder()
            .url("$backendUrl/skins/")
            .get()
            .build()

        client.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                runOnUiThread {
                    Toast.makeText(
                        this@MainActivity,
                        "Failed to fetch skins",
                        Toast.LENGTH_SHORT
                    ).show()
                }
            }

            override fun onResponse(call: Call, response: Response) {
                response.body?.string()?.let { body ->
                    val skins = mutableListOf<String>()
                    try {
                        val json = JSONObject(body)
                        val arr = json.getJSONArray("skins")
                        for (i in 0 until arr.length()) {
                            skins.add(arr.getString(i))
                        }
                    } catch (e: Exception) {
                        runOnUiThread {
                            Toast.makeText(
                                this@MainActivity,
                                "JSON parse error",
                                Toast.LENGTH_SHORT
                            ).show()
                        }
                    }
                    runOnUiThread { callback(skins) }
                }
            }
        })
    }

    private fun addItemToBackend(itemName: String, wear: String) {
        val json = """{"name":"$itemName","wear":"$wear"}"""
        val body = json.toRequestBody("application/json; charset=utf-8".toMediaType())
        val request = Request.Builder()
            .url("$backendUrl/add-item/")
            .post(body)
            .build()

        client.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                runOnUiThread {
                    Toast.makeText(
                        this@MainActivity,
                        "Error: ${e.message}",
                        Toast.LENGTH_SHORT
                    ).show()
                }
            }

            override fun onResponse(call: Call, response: Response) {
                runOnUiThread {
                    if (response.isSuccessful) {
                        Toast.makeText(this@MainActivity, "Item added!", Toast.LENGTH_SHORT).show()
                        refreshWatchlist()
                    } else {
                        Toast.makeText(
                            this@MainActivity,
                            "Error: ${response.code}",
                            Toast.LENGTH_SHORT
                        ).show()
                    }
                }
            }
        })
    }

    public fun removeItemFromBackendById(itemId: Int) {
        val url = "$backendUrl/remove-item/$itemId"
        val request = Request.Builder()
            .url(url)
            .delete()
            .build()

        client.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                runOnUiThread {
                    Toast.makeText(
                        this@MainActivity,
                        "Error: ${e.message}",
                        Toast.LENGTH_SHORT
                    ).show()
                }
            }

            override fun onResponse(call: Call, response: Response) {
                runOnUiThread {
                    if (response.isSuccessful) {
                        Toast.makeText(
                            this@MainActivity,
                            "Item removed",
                            Toast.LENGTH_SHORT
                        ).show()
                        refreshWatchlist()  // reload the updated list with icons etc.
                    } else {
                        Toast.makeText(
                            this@MainActivity,
                            "Error: ${response.code}",
                            Toast.LENGTH_SHORT
                        ).show()
                    }
                }
            }
        })
    }


    private fun refreshWatchlist() {
        val request = Request.Builder()
            .url("$backendUrl/items/")
            .get()
            .build()

        client.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                runOnUiThread {
                    Toast.makeText(
                        this@MainActivity,
                        "Failed to load watchlist",
                        Toast.LENGTH_SHORT
                    ).show()
                }
            }

            override fun onResponse(call: Call, response: Response) {
                response.body?.string()?.let { body ->
                    try {
                        val json = JSONObject(body)
                        val arr = json.getJSONArray("items")
                        val newItems = mutableListOf<SkinItem>()

                        for (i in 0 until arr.length()) {
                            val obj = arr.getJSONObject(i)
                            val id = obj.getInt("id")
                            val name = obj.getString("name")
                            val wear = obj.getString("wear")
                            val price = obj.optDouble("price", 0.0)
                            val iconUrl = obj.optString("icon_url", "")
                            val change24h = obj.optDouble("change_24h", 0.0)

                            Log.d("ICON_DEBUG", "Item: $name | URL: $iconUrl")


                            newItems.add(
                                SkinItem(
                                    id = id,
                                    name = name,
                                    wear = wear,
                                    price = price,
                                    iconUrl = iconUrl,
                                    change24h = change24h
                                )
                            )
                        }



                        runOnUiThread {
                            watchlist.clear()
                            watchlist.addAll(newItems)
                            adapter.notifyDataSetChanged()
                        }
                    } catch (e: Exception) {
                        Log.e("API_ERROR", "JSON parse error", e)
                        runOnUiThread {
                            Toast.makeText(
                                this@MainActivity,
                                "JSON parse error",
                                Toast.LENGTH_SHORT
                            ).show()
                        }
                    }
                }
            }
        })
    }
}


class SkinAdapter(private val items: List<SkinItem>) :
    RecyclerView.Adapter<SkinAdapter.SkinViewHolder>() {

    class SkinViewHolder(view: android.view.View) : RecyclerView.ViewHolder(view) {
        val icon: ImageView = view.findViewById(R.id.itemIcon)
        val name: TextView = view.findViewById(R.id.itemName)
        val price: TextView = view.findViewById(R.id.itemPrice)
        val change24h: TextView = view.findViewById(R.id.itemChange24h)

    }

    override fun onCreateViewHolder(parent: android.view.ViewGroup, viewType: Int): SkinViewHolder {
        val view = android.view.LayoutInflater.from(parent.context)
            .inflate(R.layout.item_skin, parent, false)
        return SkinViewHolder(view)
    }

    override fun onBindViewHolder(holder: SkinViewHolder, position: Int) {
        val item = items[position]

        holder.name.text = "${item.name} (${item.wear})"
        holder.price.text = "$${String.format("%.2f", item.price)}"


        // 24hr change
        val change = item.change24h
        holder.change24h.text = String.format("%.2f%%", change)
        if (change > 0) {
            holder.change24h.setTextColor(android.graphics.Color.parseColor("#4CAF50"))
        } else if (change < 0) {
            holder.change24h.setTextColor(android.graphics.Color.parseColor("#F44336"))
        } else {
            holder.change24h.setTextColor(android.graphics.Color.GRAY) // neutral
        }

        val url = item.iconUrl

        if (url.isNotBlank()) {
            Glide.with(holder.itemView.context)
                .load(url)
                .placeholder(android.R.drawable.ic_menu_gallery)
                .error(android.R.drawable.ic_delete)
                .into(holder.icon)
        } else {
            holder.icon.setImageResource(android.R.drawable.ic_menu_report_image)
        }

        // Delete when holding icon
        holder.itemView.setOnLongClickListener {
            AlertDialog.Builder(holder.itemView.context)
                .setTitle("Remove Item")
                .setMessage("Do you want to remove ${item.name} (${item.wear})?")
                .setPositiveButton("Yes") { _, _ ->
                    if (holder.itemView.context is MainActivity) {
                        (holder.itemView.context as MainActivity).removeItemFromBackendById(item.id)
                    }
                }
                .setNegativeButton("Cancel", null)
                .show()
            true
        }
    }



    override fun getItemCount(): Int = items.size
}
