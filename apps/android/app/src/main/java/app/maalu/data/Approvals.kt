package app.maalu.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** One line of what an API key sent, with names in place of ids ("Account" · "BML Current"). */
@Serializable
data class ApprovalDetail(val label: String, val value: String)

/**
 * A change asked for with an API key (an AI agent, a script), waiting on Pending: nothing has changed until a person approves it
 * (`POST approvals/{id}/approve`, which makes it as you) or rejects it. Only a signed-in person can do either, never a key.
 */
@Serializable
data class Approval(
    val id: String,
    val title: String,
    val details: List<ApprovalDetail> = emptyList(),
    @SerialName("key_name") val keyName: String,
    @SerialName("created_at") val createdAt: String,
)
