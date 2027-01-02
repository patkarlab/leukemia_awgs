FROM localhost/leukemia_awgs/awgs_sv:1
USER 0:0
# sparsh: its packages stand in assets/software/sparsh.packages.tsv
COPY ["/goast/leukemia_awgs_refs/envs/sparsh_v1.1.0", "/goast/leukemia_awgs_refs/envs/sparsh_v1.1.0/"]
ENV CONDA_DEFAULT_ENV="sparsh_v1.1.0"
ENV CONDA_PREFIX="/goast/leukemia_awgs_refs/envs/sparsh_v1.1.0"
ENV MKL_INTERFACE_LAYER="LP64,GNU"
ENV PATH="/goast/leukemia_awgs_refs/envs/sparsh_v1.1.0/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ENV XDG_DATA_DIRS="/goast/leukemia_awgs_refs/envs/sparsh_v1.1.0/share:/usr/share"
ENV XML_CATALOG_FILES="file:///goast/leukemia_awgs_refs/envs/sparsh_v1.1.0/etc/xml/catalog file:///etc/xml/catalog"
CMD ["/bin/bash"]
