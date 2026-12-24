FROM neo4j:5.26-community
LABEL org.opencontainers.image.title="MedQA V3 combined knowledge graph"
COPY seed /opt/medqa/seed
COPY start.sh healthcheck.sh /opt/medqa/
RUN chmod +x /opt/medqa/start.sh /opt/medqa/healthcheck.sh
ENTRYPOINT ["tini", "-g", "--", "/opt/medqa/start.sh"]
