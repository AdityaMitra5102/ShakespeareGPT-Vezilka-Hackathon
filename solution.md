# ShakespeareGPT

# Idea:

One of the most commonly ocurring problems with RAGs and other RAG based applications is the synchronization of permissions between the corpus and the vector databases. This leads to leakage of information. For example, a person A might not be authorized to view document X, but a Chatbot may reveal the contents of document X to the person. This leads to a privacy risk and is critical in enterprise scenarios. 

The goal of the solution is to solve the same by tying the corpus and vector databases together under the same permission model. And we decided to not re-invent the wheel when NTFS file shares already provides the requirements for the same. And Windows file shares and Windows servers are one of the most widely used file share servers in enterprise environment, owing to the user and access control flexibility provided by Windows and Microsoft Active Directory.

# Goal:

The goal of the system is to inherit the permissions of the files in the corpus for their corresponding vector databases for running queries. This is achieved by utilizing the ADS (Alternate Data Streams) functionality of Windows NTFS where every stream of the same file maintains the same permissions as the file. The file share server runs a watchdog that listens to file creation and updation on the network share, embeds the files and stores it in the alternate data stream of the same file.

The clients running the RAG client can searches only through the vector databases in the ADS of the files it has access to. The strong permissions model of Windows, which supports Active Directories, LDAP and other identity mechanisms is directly used to control access to the vector stores without creating a whole seperate identity for the RAG/ Chatbot which is problematic.

## Security:

It is quite evident from the description that a vulnerability exists where an user with authorized write access to the files may tamper the vector stores of the files, to misguide the RAGs of other users. To deal with this, in a third data stream, integrity checks of the file content, the vector store are stored, signed by the server when the embedding is done. The client first validates the integrity of the file, to ensure it contains the same data that was there during the embedding and then validates the integrity of the vector store to confirm it has not been tampered with. 

The certificate of the server is saved in a read-only file on the network share itself, which cannot be modified by other users. This certificate is used to validate the signature on the third data stream to ensure the vector stores has not been tampered with and it is reliable.

# Data:

We have not used any Vezilka dataset, since this project does not demand any. We used AI generated short stories to test the program.

# Models:

- Qwen3 Embedding 0.6B: For embedding the files on the network share and the queries
- Whisper: To convert audio files to text for embedding.
- PaddleOCR: To read text from images
- Qwen4: Text generation for the RAG

# How is it built?

The solution is built on two parts: One for the server side embeddings, creating network share and maintaining permissions. While the other part is on the client side RAG.

For server side the following tech stack has been used:
- Network share and permissions: Native CLI tools like `icacls` and `net share`
- Embedding and vector stores: The models mentioned above and `FAISS` as vector store.
- For monitoring the share: `watchdog` library.

For client side the following tech stack has been used:
- For the GUI: `tkinter`
- For RAG: The embedding and text generation models mentioned above, along with `langchain`.

The server first creates the network share and publishes its certificate as a read-only file. It then watches for other files creation and modifications. On listening to them, it embeds the file to a vector store, generates the hashes for integrity checks, performs a signature on the hashes and stores the vector store and the signature in different streams.

The client on receiving a query, traverses through the network share, validates the signatures on the files and vector stores and uses them only if the validation matches. It takes the top 4 similar chunks from all the files to answer the user queries.

# Link:

https://adityamitra5102.github.io/ShakespeareGPT-Vezilka-Hackathon/

# Future scope:

- Adding support for other platforms like MacOS and Linux
- If big files are updated, we should embed only the updated portion instead of re-embedding the whole file. This will be achieved by a chunk-wise integrity check.