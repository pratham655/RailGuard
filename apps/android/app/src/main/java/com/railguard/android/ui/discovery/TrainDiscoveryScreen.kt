package com.railguard.android.ui.discovery

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.railguard.android.data.model.TrainSummary

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TrainDiscoveryScreen(
    onTrainSelected: (TrainSummary) -> Unit,
    onBack: () -> Unit
) {
    var searchQuery by remember { mutableStateOf("") }

    val verifiedSchedules = remember {
        listOf(
            TrainSummary("20607", "MGR Chennai Central - Mysuru Vande Bharat Express", "Vande Bharat", "MAS", "MYS", 497.0, isDemo = false),
            TrainSummary("12951", "Mumbai Tejas Rajdhani Express", "Rajdhani", "MMCT", "NDLS", 1386.0, isDemo = false),
            TrainSummary("12004", "Lucknow Shatabdi Express", "Shatabdi", "NDLS", "LKO", 513.0, isDemo = false),
            TrainSummary("22691", "Bengaluru Rajdhani Express", "Rajdhani", "SBC", "NDLS", 2365.0, isDemo = false),
            TrainSummary("22436", "New Delhi - Varanasi Vande Bharat Express", "Vande Bharat", "NDLS", "BSB", 759.0, isDemo = false)
        )
    }

    val filteredTrains = remember(searchQuery) {
        if (searchQuery.isBlank()) verifiedSchedules
        else verifiedSchedules.filter {
            it.trainNumber.contains(searchQuery.trim(), ignoreCase = true) ||
                it.trainName.contains(searchQuery.trim(), ignoreCase = true) ||
                it.originCode.contains(searchQuery.trim(), ignoreCase = true) ||
                it.destinationCode.contains(searchQuery.trim(), ignoreCase = true)
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFFF8FAFC))
            .padding(16.dp)
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth()
        ) {
            TextButton(onClick = onBack) {
                Text("← Back", color = Color(0xFF0284C7), fontWeight = FontWeight.SemiBold)
            }
            Spacer(modifier = Modifier.weight(1f))
            Text(
                text = "Discover Trains",
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
                color = Color(0xFF0F172A)
            )
            Spacer(modifier = Modifier.weight(1f))
        }

        Spacer(modifier = Modifier.height(12.dp))

        OutlinedTextField(
            value = searchQuery,
            onValueChange = { searchQuery = it },
            placeholder = { Text("Search train # or station (e.g. 20607, MAS)...", color = Color(0xFF94A3B8)) },
            colors = OutlinedTextFieldDefaults.colors(
                focusedContainerColor = Color.White,
                unfocusedContainerColor = Color.White,
                focusedTextColor = Color(0xFF0F172A),
                unfocusedTextColor = Color(0xFF0F172A),
                focusedBorderColor = Color(0xFF0284C7),
                unfocusedBorderColor = Color(0xFFE2E8F0)
            ),
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(14.dp)
        )

        Spacer(modifier = Modifier.height(16.dp))

        Text(
            text = "VERIFIED TRAINS (${filteredTrains.size})",
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            color = Color(0xFF64748B),
            letterSpacing = 1.sp
        )

        Spacer(modifier = Modifier.height(8.dp))

        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(filteredTrains) { train ->
                Card(
                    colors = CardDefaults.cardColors(containerColor = Color.White),
                    shape = RoundedCornerShape(16.dp),
                    elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable { onTrainSelected(train) }
                ) {
                    Column(modifier = Modifier.padding(16.dp)) {
                        Row(
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                text = train.trainNumber,
                                fontWeight = FontWeight.Black,
                                fontSize = 18.sp,
                                color = Color(0xFF0284C7)
                            )
                            Surface(
                                color = Color(0xFFFFEDD5),
                                shape = RoundedCornerShape(6.dp)
                            ) {
                                Text(
                                    text = train.trainType.uppercase(),
                                    color = Color(0xFFC2410C),
                                    fontSize = 10.sp,
                                    fontWeight = FontWeight.Bold,
                                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                                )
                            }
                        }
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = train.trainName,
                            fontWeight = FontWeight.Bold,
                            color = Color(0xFF0F172A),
                            fontSize = 14.sp
                        )
                        Spacer(modifier = Modifier.height(6.dp))
                        Row(
                            horizontalArrangement = Arrangement.SpaceBetween,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                text = "${train.originCode} → ${train.destinationCode}",
                                color = Color(0xFF475569),
                                fontSize = 12.sp,
                                fontWeight = FontWeight.SemiBold
                            )
                            Text(
                                text = "${train.totalDistanceKm} km",
                                color = Color(0xFF0D9488),
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Bold
                            )
                        }
                    }
                }
            }
        }
    }
}
